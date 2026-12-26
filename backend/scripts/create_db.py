"""Provision a NEW project database on a local PostgreSQL instance. No password changes."""

import os
from contextlib import closing

import psycopg
from dotenv import dotenv_values
from psycopg import sql

from app.core.config import WORKSPACE, DatabaseSettings, get_settings


def admin_connect(settings: DatabaseSettings, database: str = "postgres") -> psycopg.Connection:
    password = (
        os.getenv("PGPASSWORD")
        or os.getenv("POSTGRES_PASSWORD")
        or dotenv_values(WORKSPACE / ".env").get("POSTGRES_PASSWORD")
    )
    return psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=database,
        user=os.getenv("PGUSER", "postgres"),
        password=password or None,
        autocommit=True,
        connect_timeout=8,
    )


def create_database(admin: psycopg.Connection, settings: DatabaseSettings) -> None:
    """Keep the admin as owner. The project role can only create objects in public."""
    database = sql.Identifier(settings.db_name)
    login = sql.Identifier(settings.db_user)
    admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(database))
    admin.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(database))
    admin.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(database, login))
    with admin_connect(settings, settings.db_name) as conn, conn.transaction():
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        conn.execute(sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(login))


def main() -> None:
    settings = get_settings()
    with closing(admin_connect(settings)) as admin:
        if admin.info.server_version < 160000:
            raise SystemExit("需要 PostgreSQL 16 或更高版本。")
        if not admin.execute(
            "SELECT 1 FROM pg_available_extensions WHERE name='vector'"
        ).fetchone():
            raise SystemExit("当前 PostgreSQL 实例未安装 pgvector，请先安装扩展或使用 Docker。")
        if admin.execute(
            "SELECT 1 FROM pg_database WHERE datname=%s", (settings.db_name,)
        ).fetchone():
            raise SystemExit("目标数据库已存在，未修改。已有项目请直接运行迁移。")
        if admin.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (settings.db_user,)).fetchone():
            raise SystemExit("目标角色已存在，未修改。请为新项目设置独立的 DB_USER。")
        admin.execute(
            sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}").format(
                sql.Identifier(settings.db_user),
                sql.Literal(settings.db_password.get_secret_value()),
            )
        )
        create_database(admin, settings)
    print(f"已创建 {settings.db_name}，已启用 vector。应用账号为 {settings.db_user}。")


if __name__ == "__main__":
    main()
