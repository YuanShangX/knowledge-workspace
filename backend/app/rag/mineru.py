"""Explicitly configured MinerU. Each request is a single PDF page for exact citations."""

import asyncio
import time
from io import BytesIO
from zipfile import ZipFile

import httpx

from app.core.settings import settings


def from_zip(body: bytes) -> str:
    with ZipFile(BytesIO(body)) as z:
        file = next(f for f in z.infolist() if f.filename.endswith(".md"))
        if file.file_size > 20_000_000:
            raise ValueError("解析结果过大")
        return z.read(file).decode("utf-8").strip()


async def parse_page(pdf: bytes) -> str:
    config = settings()
    token = config.mineru_token
    url = (config.mineru_url or "https://mineru.net").rstrip("/")
    headers = {"Authorization": "Bearer " + token.get_secret_value()} if token else {}
    async with httpx.AsyncClient(
        timeout=config.mineru_timeout, follow_redirects=True, trust_env=False
    ) as client:
        if url.endswith("/file_parse"):
            response = await client.post(
                url,
                headers=headers,
                files={"files": ("page.pdf", pdf, "application/pdf")},
                data={
                    "return_md": "true",
                    "parse_method": "auto",
                    "formula_enable": "true",
                    "table_enable": "true",
                },
            )
            response.raise_for_status()
            return next(iter(response.json()["results"].values()))["md_content"].strip()
        premium = bool(token)
        prefix = url + ("/api/v4" if premium else "/api/v1/agent/parse")
        endpoint = prefix + ("/file-urls/batch" if premium else "/file")
        body = (
            {"files": [{"name": "page.pdf", "is_ocr": True}], "model_version": "pipeline"}
            if premium
            else {"file_name": "page.pdf", "language": "ch"}
        )
        response = await client.post(endpoint, headers=headers, json=body)
        response.raise_for_status()
        data = response.json()["data"]
        upload = data["file_urls"][0] if premium else data["file_url"]
        if httpx.URL(upload).scheme != "https":
            raise ValueError("需要 HTTPS 上传地址")
        result = await client.put(upload, content=pdf)
        result.raise_for_status()
        poll = prefix + (
            "/extract-results/batch/" + data["batch_id"] if premium else "/" + data["task_id"]
        )
        deadline = time.monotonic() + config.mineru_timeout
        while time.monotonic() < deadline:
            await asyncio.sleep(2)
            result = await client.get(poll, headers=headers)
            result.raise_for_status()
            job = result.json()["data"]
            if premium:
                job = job["extract_result"][0]
            if job["state"] == "failed":
                raise ValueError("MinerU 解析失败")
            if job["state"] == "done":
                link = job["full_zip_url"] if premium else job["markdown_url"]
                if httpx.URL(link).scheme != "https":
                    raise ValueError("需要 HTTPS 下载地址")
                result = await client.get(link)
                result.raise_for_status()
                return (
                    from_zip(result.content) if premium else result.content.decode("utf-8").strip()
                )
        raise TimeoutError("MinerU 解析超时")
