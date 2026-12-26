"""Describe all business tables and columns in Chinese for database clients."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# Frozen at this revision. Do not import mutable application metadata here.
SCHEMA = {
    "users": {
        "table": "用户账号",
        "columns": {
            "username": "登录用户名",
            "email": "邮箱，已填写时唯一",
            "password_hash": "密码哈希值",
            "is_active": "账号是否启用",
        },
    },
    "user_profiles": {
        "table": "学习目标、讲解偏好与伴学记忆",
        "columns": {
            "user_id": "用户主键，每个账号至多一份画像",
            "target_exam_type": "当前学习或备考目标",
            "target_exam_date": "目标考试日期",
            "target_subjects": "目标科目列表",
            "preferred_style": "偏好的讲解方式",
            "daily_study_minutes": "每日可用学习时长，单位为分钟",
            "agent_memory_notes": "学习画像与薄弱点摘要",
        },
    },
    "folders": {
        "table": "用户资料的多级文件夹",
        "columns": {
            "parent_id": "上级文件夹，根目录下为空",
            "name": "文件夹名称，同一用户同级唯一",
            "sort_order": "同级显示顺序",
        },
    },
    "documents": {
        "table": "上传文档及解析与索引状态",
        "columns": {
            "folder_id": "所在文件夹，根目录下为空",
            "file_name": "原始文件名",
            "file_type": "文件类型，支持 pdf、docx、md",
            "file_size": "原文件字节数",
            "storage_path": "原始文件存储路径",
            "parsed_md_path": "解析后 Markdown 存储路径",
            "page_count": "文档页数",
            "is_indexed": "是否允许加入资料检索",
            "parse_status": "处理状态，依次为 uploaded、parsing、indexing、ready，失败为 failed",
            "error_msg": "最近一次解析或索引失败的原因",
        },
    },
    "notes": {
        "table": "Markdown 笔记、复习总结和错题归纳",
        "columns": {
            "folder_id": "所在文件夹，根目录下为空",
            "document_id": "同步到检索索引的文档 ID，可为空",
            "title": "笔记标题",
            "content_md": "Markdown 笔记正文",
            "note_type": "笔记类型，general 普通、review_summary 复习、wrong_summary 错题",
        },
    },
    "document_chunks": {
        "table": "可追溯到原文页码的文本切片与检索向量",
        "columns": {
            "document_id": "来源文档",
            "folder_id": "从来源文档同步的文件夹 ID",
            "chunk_index": "文档内切片序号，从 0 开始",
            "page_no": "原文页码，从 1 开始，无固定分页时可为空",
            "heading": "章节标题路径",
            "content": "切片原文",
            "tsv": "标题和正文自动生成的全文检索列",
            "embedding": "BGE-M3 1024 维向量，按余弦距离检索",
            "metadata": "切片扩展元数据",
        },
    },
    "pdf_highlights": {
        "table": "PDF 划词高亮与批注",
        "columns": {
            "document_id": "被标注的文档",
            "page_no": "标注页码，从 1 开始",
            "selected_text": "选中的原文",
            "rects": "相对于页面宽高的归一化矩形列表",
            "color": "高亮颜色",
            "comment": "用户批注",
        },
    },
    "chat_sessions": {
        "table": "主伴学助手的会话与检索范围",
        "columns": {
            "title": "会话标题",
            "thread_id": "主伴学检查点线程 ID，禁止使用批改前缀",
            "default_mode": "默认模式，rag 资料增强、general 通用问答",
            "scope_folder_id": "限定检索文件夹，覆盖所有子目录",
            "scope_document_id": "限定检索文档，两个范围均为空时查询全部资料",
        },
    },
    "chat_messages": {
        "table": "伴学消息、引用证据与工具调用记录",
        "columns": {
            "session_id": "所属伴学会话",
            "role": "消息角色，user 用户或 assistant 助手",
            "mode_used": "本轮实际使用的问答模式",
            "content": "消息正文",
            "cropped_image_path": "框选截图存储路径",
            "citations": "原文引用列表，包含文档、页码和片段",
            "tool_calls": "工具调用记录列表",
        },
    },
    "knowledge_points": {
        "table": "用户的层级知识点目录",
        "columns": {
            "folder_id": "关联资料文件夹",
            "parent_id": "上级知识点",
            "name": "知识点名称",
            "subject": "所属科目",
            "description": "知识点说明",
            "related_doc_ids": "相关文档 ID 列表，读取时按当前用户过滤",
        },
    },
    "user_knowledge_states": {
        "table": "知识点掌握度与学习统计",
        "columns": {
            "knowledge_point_id": "知识点，每个知识点至多一条当前状态",
            "mastery_score": "掌握度百分数，范围为 0 至 100",
            "practice_count": "累计练习次数",
            "wrong_count": "累计出错次数",
            "last_studied_at": "最近学习时间",
            "last_reviewed_at": "最近复习时间",
            "ai_evaluation": "AI 薄弱点分析和建议",
        },
    },
    "questions": {
        "table": "个人结构化题库",
        "columns": {
            "knowledge_point_id": "关联知识点",
            "question_type": "题型，single 单选、multiple 多选、judge 判断、short 简答、calc 计算",
            "difficulty": "难度，easy、medium 或 hard",
            "stem_md": "Markdown 题干",
            "options": "题目选项",
            "correct_answer": "参考答案",
            "explanation_md": "Markdown 解析",
            "source_type": "题目来源，ai_gen 生成或 homework 作业",
        },
    },
    "exam_papers": {
        "table": "测试卷及提交成绩",
        "columns": {
            "title": "试卷标题",
            "subject": "考试科目",
            "items": "按顺序保存题目 ID 和每题分值",
            "total_score": "试卷总分",
            "obtained_score": "实际得分，待批改时可为空",
            "status": "试卷状态，draft 草稿或 completed 已完成",
            "submitted_at": "交卷时间",
        },
    },
    "question_attempts": {
        "table": "在线练习和试卷的逐题作答记录",
        "columns": {
            "question_id": "作答题目",
            "paper_id": "所属试卷，独立练习时为空",
            "user_answer": "学生提交的答案",
            "is_correct": "判分结果，未判分时可为空",
            "score_awarded": "本次得分",
            "ai_feedback": "本次作答的 AI 反馈",
        },
    },
    "wrong_questions": {
        "table": "练习错题及作业错题快照",
        "columns": {
            "question_id": "来源题库 ID，外部作业可为空",
            "knowledge_point_id": "关联知识点",
            "question_snapshot": "原题、答案和解析快照",
            "user_wrong_answer": "学生的错误答案",
            "error_type": "错因分类",
            "wrong_count": "累计出错次数",
            "review_count": "复习次数",
            "is_mastered": "是否已掌握",
            "last_wrong_at": "最近一次出错时间",
        },
    },
    "homework_submissions": {
        "table": "隔离式视觉批改任务",
        "columns": {
            "title": "作业标题",
            "subject": "作业科目",
            "grading_thread_id": "数据库生成的独立批改线程 ID，格式为 grading 加冒号和批次 ID",
            "files": "上传的作业图片或 PDF 文件列表",
            "status": "批改状态，pending、grading、completed 或 failed",
            "total_questions": "本批次题目总数",
            "wrong_count": "本批次错题数",
            "overall_comment": "整体评价",
        },
    },
    "homework_grading_items": {
        "table": "作业逐题判分、圈错坐标与解析",
        "columns": {
            "submission_id": "所属批改批次",
            "file_index": "批次内文件序号，从 0 开始",
            "page_no": "原始文件页码，从 1 开始",
            "question_no": "题号或小题号",
            "judgment": "判分结论，correct 正确、wrong 错误、partial 部分正确",
            "bbox": "原图归一化坐标 [x0,y0,x1,y1]，范围 0 至 1",
            "confidence": "模型置信度，范围 0 至 1",
            "needs_review": "是否需要人工复核",
            "error_type": "错因分类",
            "short_comment": "原图标注旁的简短批注",
            "detailed_explanation": "逐题详细解析",
            "ocr_question_text": "识别的题干",
            "student_answer_text": "识别的学生答案",
            "knowledge_point_id": "关联知识点",
            "saved_to_wrong_book": "是否已写入错题本",
        },
    },
    "study_plans": {
        "table": "阶段、周和日学习计划",
        "columns": {
            "title": "计划标题",
            "plan_scope": "计划粒度，daily 日、weekly 周、stage 阶段",
            "start_date": "计划开始日期",
            "end_date": "计划结束日期",
            "input_snapshot": "生成计划时的掌握度、错题和历史完成率等依据",
            "content_md": "Markdown 计划正文",
            "completion_rate": "完成率百分数，范围 0 至 100",
            "status": "计划状态，active 生效或 archived 归档",
        },
    },
    "study_tasks": {
        "table": "每日待办与学习任务",
        "columns": {
            "plan_id": "来源学习计划，独立任务可为空",
            "knowledge_point_id": "关联知识点",
            "title": "任务标题",
            "scheduled_date": "计划执行日期",
            "estimated_minutes": "预计学习分钟数",
            "status": "任务状态，todo 待办、in_progress 进行中、done 完成",
            "created_by": "创建来源，user 用户、plan 计划或 agent 助手",
            "completed_at": "实际完成时间",
        },
    },
    "focus_sessions": {
        "table": "番茄钟计时与专注历史",
        "columns": {
            "task_id": "关联待办，独立计时可为空",
            "planned_minutes": "计划专注分钟数",
            "actual_seconds": "实际专注秒数",
            "status": "计时状态，running 进行中、completed 完成、aborted 中止",
            "started_at": "计时开始时间",
            "ended_at": "计时结束时间",
        },
    },
    "exam_infos": {
        "table": "考试日程与官方信息",
        "columns": {
            "exam_code": "唯一考试代码",
            "exam_name": "考试名称",
            "description": "考试简介",
            "subjects": "考试科目列表",
            "timeline": "报名、准考证、考试和查分等节点",
            "next_exam_date": "下次考试日期，未公布时为空",
            "official_links": "官方报名和资料链接",
        },
    },
    "grad_school_infos": {
        "table": "考研院校专业与年度招生信息",
        "columns": {
            "school_name": "院校名称",
            "college_name": "学院名称",
            "major_code": "专业代码，保留前导零",
            "major_name": "专业名称",
            "exam_subjects": "考试科目列表",
            "year": "招生年度",
            "enroll_count": "招生人数，未公布时为空",
            "retest_score_line": "复试分数线及单科要求",
            "min_admit_score": "最低录取分数，未公布时为空",
            "avg_admit_score": "平均录取分数，未公布时为空",
            "ratio_note": "报录比及统计口径说明",
            "source_url": "官方数据来源链接",
        },
    },
}

# The timestamp and ownership mixins are shared by multiple tables.
COMMON = {
    "id": ("记录主键", set(SCHEMA) - {"user_profiles"}),
    "user_id": (
        "所属用户",
        set(SCHEMA)
        - {
            "users",
            "exam_infos",
            "grad_school_infos",
            "chat_messages",
            "user_profiles",
        },
    ),
    "created_at": (
        "创建时间",
        {
            "users",
            "folders",
            "documents",
            "notes",
            "document_chunks",
            "pdf_highlights",
            "chat_sessions",
            "chat_messages",
            "questions",
            "exam_papers",
            "question_attempts",
            "homework_submissions",
            "homework_grading_items",
            "study_plans",
        },
    ),
    "updated_at": (
        "最近更新时间",
        {"user_profiles", "documents", "notes", "chat_sessions", "exam_infos", "grad_school_infos"},
    ),
}


def _apply(*, remove: bool) -> None:
    for table, description in SCHEMA.items():
        if remove:
            op.drop_table_comment(table)
        else:
            op.create_table_comment(table, description["table"])
        columns = dict(description["columns"])
        for name, (label, tables) in COMMON.items():
            if table in tables:
                columns[name] = label
        for column, label in columns.items():
            op.alter_column(table, column, comment=None if remove else label)


def upgrade() -> None:
    _apply(remove=False)


def downgrade() -> None:
    _apply(remove=True)
