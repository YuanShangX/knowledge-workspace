-- AI 个性化学习知识工作台 | PostgreSQL 16+ 与 pgvector | UTF-8
-- 仅供全新空库初始化，包含 22 张业务表及 Alembic 版本记录。
-- 由 python -m scripts.export_schema 生成。已有项目请用 Alembic 增量升级。
-- LangGraph 检查点表另由 python -m scripts.setup_checkpoints 管理。

BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE exam_infos (
    exam_code VARCHAR(64) NOT NULL,
    exam_name VARCHAR(128) NOT NULL,
    description TEXT,
    subjects JSONB DEFAULT '[]'::jsonb NOT NULL,
    timeline JSONB DEFAULT '[]'::jsonb NOT NULL,
    next_exam_date DATE,
    official_links JSONB DEFAULT '[]'::jsonb NOT NULL,
    id BIGSERIAL NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_exam_infos PRIMARY KEY (id),
    CONSTRAINT uq_exam_infos_exam_code UNIQUE (exam_code)
);

CREATE INDEX ix_exam_infos_date ON exam_infos (next_exam_date);

CREATE TABLE grad_school_infos (
    school_name VARCHAR(128) NOT NULL,
    college_name VARCHAR(128),
    major_code VARCHAR(32),
    major_name VARCHAR(128) NOT NULL,
    exam_subjects JSONB DEFAULT '[]'::jsonb NOT NULL,
    year INTEGER NOT NULL,
    enroll_count INTEGER,
    retest_score_line VARCHAR(255),
    min_admit_score NUMERIC(7, 2),
    avg_admit_score NUMERIC(7, 2),
    ratio_note VARCHAR(255),
    source_url TEXT,
    id BIGSERIAL NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_grad_school_infos PRIMARY KEY (id),
    CONSTRAINT ck_grad_school_infos_enrollment CHECK (enroll_count >= 0),
    CONSTRAINT ck_grad_school_infos_year CHECK (year BETWEEN 1000 AND 9999)
);

CREATE INDEX ix_grad_school_major_year ON grad_school_infos (school_name, major_code, year);

CREATE TABLE users (
    username VARCHAR(64) NOT NULL,
    email VARCHAR(254),
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    id BIGSERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_users PRIMARY KEY (id),
    CONSTRAINT ck_users_username_not_blank CHECK (btrim(username) <> ''),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT uq_users_username UNIQUE (username)
);

CREATE TABLE exam_papers (
    title VARCHAR(255) NOT NULL,
    subject VARCHAR(128),
    items JSONB DEFAULT '[]'::jsonb NOT NULL,
    total_score NUMERIC(9, 2) DEFAULT '0' NOT NULL,
    obtained_score NUMERIC(9, 2),
    status VARCHAR(16) DEFAULT 'draft' NOT NULL,
    submitted_at TIMESTAMP WITH TIME ZONE,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_exam_papers PRIMARY KEY (id),
    CONSTRAINT ck_exam_papers_items CHECK (jsonb_typeof(items) = 'array'),
    CONSTRAINT ck_exam_papers_status CHECK (status IN ('draft','completed')),
    CONSTRAINT ck_exam_papers_scores CHECK (total_score >= 0 AND obtained_score BETWEEN 0 AND total_score),
    CONSTRAINT fk_exam_papers_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_exam_papers_id_user_id UNIQUE (id, user_id)
);

CREATE INDEX ix_exam_papers_user_created ON exam_papers (user_id, created_at);

CREATE TABLE folders (
    parent_id BIGINT,
    name VARCHAR(255) NOT NULL,
    sort_order INTEGER DEFAULT '0' NOT NULL,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_folders PRIMARY KEY (id),
    CONSTRAINT ck_folders_name_not_blank CHECK (btrim(name) <> ''),
    CONSTRAINT ck_folders_not_own_parent CHECK (parent_id <> id),
    CONSTRAINT fk_folders_parent_id_folders FOREIGN KEY(parent_id, user_id) REFERENCES folders (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_folders_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_folders_id_user_id UNIQUE (id, user_id),
    CONSTRAINT uq_folders_user_id_parent_id_name UNIQUE NULLS NOT DISTINCT (user_id, parent_id, name)
);

CREATE TABLE homework_submissions (
    title VARCHAR(255) NOT NULL,
    subject VARCHAR(128),
    grading_thread_id VARCHAR(128) GENERATED ALWAYS AS ('grading:' || id::text) STORED NOT NULL,
    files JSONB DEFAULT '[]'::jsonb NOT NULL,
    status VARCHAR(16) DEFAULT 'pending' NOT NULL,
    total_questions INTEGER DEFAULT '0' NOT NULL,
    wrong_count INTEGER DEFAULT '0' NOT NULL,
    overall_comment TEXT,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_homework_submissions PRIMARY KEY (id),
    CONSTRAINT ck_homework_submissions_files CHECK (jsonb_typeof(files) = 'array'),
    CONSTRAINT ck_homework_submissions_status CHECK (status IN ('pending','grading','completed','failed')),
    CONSTRAINT ck_homework_submissions_counts CHECK (wrong_count BETWEEN 0 AND total_questions),
    CONSTRAINT fk_homework_submissions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_homework_submissions_grading_thread_id UNIQUE (grading_thread_id),
    CONSTRAINT uq_homework_submissions_id_user_id UNIQUE (id, user_id)
);

CREATE INDEX ix_homework_user_created ON homework_submissions (user_id, created_at);

CREATE TABLE study_plans (
    title VARCHAR(255) NOT NULL,
    plan_scope VARCHAR(16) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    input_snapshot JSONB DEFAULT '{}'::jsonb NOT NULL,
    content_md TEXT DEFAULT '' NOT NULL,
    completion_rate NUMERIC(5, 2) DEFAULT '0' NOT NULL,
    status VARCHAR(16) DEFAULT 'active' NOT NULL,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_study_plans PRIMARY KEY (id),
    CONSTRAINT ck_study_plans_scope CHECK (plan_scope IN ('daily','weekly','stage')),
    CONSTRAINT ck_study_plans_status CHECK (status IN ('active','archived')),
    CONSTRAINT ck_study_plans_completion CHECK (completion_rate BETWEEN 0 AND 100),
    CONSTRAINT ck_study_plans_date_order CHECK (end_date >= start_date),
    CONSTRAINT fk_study_plans_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_study_plans_id_user_id UNIQUE (id, user_id)
);

CREATE INDEX ix_study_plans_user_status ON study_plans (user_id, status, start_date);

CREATE TABLE user_profiles (
    user_id BIGINT NOT NULL,
    target_exam_type VARCHAR(64),
    target_exam_date DATE,
    target_subjects JSONB DEFAULT '[]'::jsonb NOT NULL,
    preferred_style VARCHAR(128),
    daily_study_minutes INTEGER,
    agent_memory_notes TEXT,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_user_profiles PRIMARY KEY (user_id),
    CONSTRAINT ck_user_profiles_subjects_array CHECK (jsonb_typeof(target_subjects) = 'array'),
    CONSTRAINT ck_user_profiles_study_minutes CHECK (daily_study_minutes BETWEEN 0 AND 1440),
    CONSTRAINT fk_user_profiles_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE documents (
    folder_id BIGINT,
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(8) NOT NULL,
    file_size BIGINT NOT NULL,
    storage_path TEXT NOT NULL,
    parsed_md_path TEXT,
    page_count INTEGER,
    is_indexed BOOLEAN DEFAULT true NOT NULL,
    parse_status VARCHAR(16) DEFAULT 'uploaded' NOT NULL,
    error_msg TEXT,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_documents PRIMARY KEY (id),
    CONSTRAINT ck_documents_file_name CHECK (btrim(file_name) <> ''),
    CONSTRAINT ck_documents_file_type CHECK (file_type IN ('pdf','docx','md')),
    CONSTRAINT ck_documents_parse_status CHECK (parse_status IN ('uploaded','parsing','indexing','ready','failed')),
    CONSTRAINT ck_documents_file_size CHECK (file_size >= 0),
    CONSTRAINT ck_documents_page_count CHECK (page_count >= 0),
    CONSTRAINT fk_documents_folder_id_folders FOREIGN KEY(folder_id, user_id) REFERENCES folders (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_documents_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_documents_id_user_id UNIQUE (id, user_id)
);

CREATE INDEX ix_documents_user_file ON documents (user_id, file_name);

CREATE INDEX ix_documents_user_folder ON documents (user_id, folder_id);

CREATE TABLE knowledge_points (
    folder_id BIGINT,
    parent_id BIGINT,
    name VARCHAR(255) NOT NULL,
    subject VARCHAR(128),
    description TEXT,
    related_doc_ids JSONB DEFAULT '[]'::jsonb NOT NULL,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    CONSTRAINT pk_knowledge_points PRIMARY KEY (id),
    CONSTRAINT ck_knowledge_points_name_not_blank CHECK (btrim(name) <> ''),
    CONSTRAINT ck_knowledge_points_related_doc_ids CHECK (jsonb_typeof(related_doc_ids) = 'array'),
    CONSTRAINT ck_knowledge_points_not_own_parent CHECK (parent_id <> id),
    CONSTRAINT fk_knowledge_points_folder_id_folders FOREIGN KEY(folder_id, user_id) REFERENCES folders (id, user_id) ON DELETE SET NULL (folder_id),
    CONSTRAINT fk_knowledge_points_parent_id_knowledge_points FOREIGN KEY(parent_id, user_id) REFERENCES knowledge_points (id, user_id) ON DELETE SET NULL (parent_id),
    CONSTRAINT fk_knowledge_points_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_knowledge_points_id_user_id UNIQUE (id, user_id)
);

CREATE INDEX ix_knowledge_points_user_folder ON knowledge_points (user_id, folder_id);

CREATE INDEX ix_knowledge_points_user_parent ON knowledge_points (user_id, parent_id);

CREATE TABLE chat_sessions (
    title VARCHAR(255) NOT NULL,
    thread_id VARCHAR(128) NOT NULL,
    default_mode VARCHAR(16) DEFAULT 'rag' NOT NULL,
    scope_folder_id BIGINT,
    scope_document_id BIGINT,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_chat_sessions PRIMARY KEY (id),
    CONSTRAINT ck_chat_sessions_study_thread CHECK (btrim(thread_id) <> '' AND left(thread_id, 8) <> 'grading:'),
    CONSTRAINT ck_chat_sessions_default_mode CHECK (default_mode IN ('rag','general')),
    CONSTRAINT ck_chat_sessions_one_scope CHECK (scope_folder_id IS NULL OR scope_document_id IS NULL),
    CONSTRAINT fk_chat_sessions_scope_document_id_documents FOREIGN KEY(scope_document_id, user_id) REFERENCES documents (id, user_id) ON DELETE SET NULL (scope_document_id),
    CONSTRAINT fk_chat_sessions_scope_folder_id_folders FOREIGN KEY(scope_folder_id, user_id) REFERENCES folders (id, user_id) ON DELETE SET NULL (scope_folder_id),
    CONSTRAINT fk_chat_sessions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_chat_sessions_thread_id UNIQUE (thread_id)
);

CREATE INDEX ix_chat_sessions_user_updated ON chat_sessions (user_id, updated_at);

CREATE TABLE document_chunks (
    document_id BIGINT NOT NULL,
    folder_id BIGINT,
    chunk_index INTEGER NOT NULL,
    page_no INTEGER,
    heading TEXT,
    content TEXT NOT NULL,
    tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', coalesce(heading, '') || ' ' || content)) STORED NOT NULL,
    embedding VECTOR(1024) NOT NULL,
    metadata JSONB DEFAULT '{}'::jsonb NOT NULL,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_document_chunks PRIMARY KEY (id),
    CONSTRAINT ck_document_chunks_chunk_index CHECK (chunk_index >= 0),
    CONSTRAINT ck_document_chunks_page_no CHECK (page_no >= 1),
    CONSTRAINT fk_document_chunks_document_id_documents FOREIGN KEY(document_id, user_id) REFERENCES documents (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_document_chunks_folder_id_folders FOREIGN KEY(folder_id, user_id) REFERENCES folders (id, user_id) ON DELETE SET NULL (folder_id),
    CONSTRAINT fk_document_chunks_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_document_chunks_document_id_chunk_index UNIQUE (document_id, chunk_index)
);

CREATE INDEX idx_chunks_embedding_hnsw ON document_chunks USING hnsw (embedding vector_cosine_ops);

CREATE INDEX idx_chunks_scope ON document_chunks (user_id, folder_id, document_id);

CREATE INDEX idx_chunks_tsv_gin ON document_chunks USING gin (tsv);

CREATE TABLE homework_grading_items (
    submission_id BIGINT NOT NULL,
    file_index INTEGER DEFAULT '0' NOT NULL,
    page_no INTEGER DEFAULT '1' NOT NULL,
    question_no VARCHAR(32),
    judgment VARCHAR(16) NOT NULL,
    bbox JSONB NOT NULL,
    confidence REAL DEFAULT '1.0' NOT NULL,
    needs_review BOOLEAN DEFAULT false NOT NULL,
    error_type VARCHAR(64),
    short_comment VARCHAR(255),
    detailed_explanation TEXT,
    ocr_question_text TEXT,
    student_answer_text TEXT,
    knowledge_point_id BIGINT,
    saved_to_wrong_book BOOLEAN DEFAULT false NOT NULL,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_homework_grading_items PRIMARY KEY (id),
    CONSTRAINT ck_homework_grading_items_normalized_bbox CHECK (
CASE WHEN jsonb_typeof(bbox) = 'array' THEN
    jsonb_array_length(bbox) = 4
    AND jsonb_typeof(bbox->0) = 'number' AND jsonb_typeof(bbox->1) = 'number'
    AND jsonb_typeof(bbox->2) = 'number' AND jsonb_typeof(bbox->3) = 'number'
    AND bbox->0 >= '0'::jsonb AND bbox->1 >= '0'::jsonb
    AND bbox->2 <= '1'::jsonb AND bbox->3 <= '1'::jsonb
    AND bbox->0 < bbox->2 AND bbox->1 < bbox->3
ELSE false END
),
    CONSTRAINT ck_homework_grading_items_judgment CHECK (judgment IN ('correct','wrong','partial')),
    CONSTRAINT ck_homework_grading_items_confidence CHECK (confidence BETWEEN 0 AND 1),
    CONSTRAINT ck_homework_grading_items_location CHECK (file_index >= 0 AND page_no >= 1),
    CONSTRAINT fk_homework_grading_items_knowledge_point_id_knowledge_points FOREIGN KEY(knowledge_point_id, user_id) REFERENCES knowledge_points (id, user_id) ON DELETE SET NULL (knowledge_point_id),
    CONSTRAINT fk_homework_grading_items_submission_id_homework_submissions FOREIGN KEY(submission_id, user_id) REFERENCES homework_submissions (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_homework_grading_items_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_grading_items_submission_page ON homework_grading_items (submission_id, file_index, page_no);

CREATE INDEX ix_grading_items_user_point ON homework_grading_items (user_id, knowledge_point_id);

CREATE TABLE notes (
    folder_id BIGINT,
    document_id BIGINT,
    title VARCHAR(255) NOT NULL,
    content_md TEXT DEFAULT '' NOT NULL,
    note_type VARCHAR(24) DEFAULT 'general' NOT NULL,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_notes PRIMARY KEY (id),
    CONSTRAINT ck_notes_note_type CHECK (note_type IN ('general','review_summary','wrong_summary')),
    CONSTRAINT fk_notes_document_id_documents FOREIGN KEY(document_id, user_id) REFERENCES documents (id, user_id) ON DELETE SET NULL (document_id),
    CONSTRAINT fk_notes_folder_id_folders FOREIGN KEY(folder_id, user_id) REFERENCES folders (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_notes_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_notes_document_id UNIQUE (document_id)
);

CREATE INDEX ix_notes_user_folder ON notes (user_id, folder_id);

CREATE TABLE pdf_highlights (
    document_id BIGINT NOT NULL,
    page_no INTEGER NOT NULL,
    selected_text TEXT NOT NULL,
    rects JSONB DEFAULT '[]'::jsonb NOT NULL,
    color VARCHAR(32),
    comment TEXT,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_pdf_highlights PRIMARY KEY (id),
    CONSTRAINT ck_pdf_highlights_rects_array CHECK (jsonb_typeof(rects) = 'array'),
    CONSTRAINT ck_pdf_highlights_page_no CHECK (page_no >= 1),
    CONSTRAINT fk_pdf_highlights_document_id_documents FOREIGN KEY(document_id, user_id) REFERENCES documents (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_pdf_highlights_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_highlights_user_doc_page ON pdf_highlights (user_id, document_id, page_no);

CREATE TABLE questions (
    knowledge_point_id BIGINT,
    question_type VARCHAR(16) NOT NULL,
    difficulty VARCHAR(16) NOT NULL,
    stem_md TEXT NOT NULL,
    options JSONB DEFAULT '[]'::jsonb NOT NULL,
    correct_answer TEXT NOT NULL,
    explanation_md TEXT,
    source_type VARCHAR(16) DEFAULT 'ai_gen' NOT NULL,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_questions PRIMARY KEY (id),
    CONSTRAINT ck_questions_difficulty CHECK (difficulty IN ('easy','medium','hard')),
    CONSTRAINT ck_questions_question_type CHECK (question_type IN ('single','multiple','judge','short','calc')),
    CONSTRAINT ck_questions_source CHECK (source_type IN ('ai_gen','homework')),
    CONSTRAINT fk_questions_knowledge_point_id_knowledge_points FOREIGN KEY(knowledge_point_id, user_id) REFERENCES knowledge_points (id, user_id) ON DELETE SET NULL (knowledge_point_id),
    CONSTRAINT fk_questions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_questions_id_user_id UNIQUE (id, user_id)
);

CREATE INDEX ix_questions_user_point ON questions (user_id, knowledge_point_id);

CREATE TABLE study_tasks (
    plan_id BIGINT,
    knowledge_point_id BIGINT,
    title VARCHAR(255) NOT NULL,
    scheduled_date DATE NOT NULL,
    estimated_minutes INTEGER,
    status VARCHAR(16) DEFAULT 'todo' NOT NULL,
    created_by VARCHAR(16) DEFAULT 'user' NOT NULL,
    completed_at TIMESTAMP WITH TIME ZONE,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    CONSTRAINT pk_study_tasks PRIMARY KEY (id),
    CONSTRAINT ck_study_tasks_created_by CHECK (created_by IN ('user','plan','agent')),
    CONSTRAINT ck_study_tasks_status CHECK (status IN ('todo','in_progress','done')),
    CONSTRAINT ck_study_tasks_estimate CHECK (estimated_minutes >= 0),
    CONSTRAINT fk_study_tasks_knowledge_point_id_knowledge_points FOREIGN KEY(knowledge_point_id, user_id) REFERENCES knowledge_points (id, user_id) ON DELETE SET NULL (knowledge_point_id),
    CONSTRAINT fk_study_tasks_plan_id_study_plans FOREIGN KEY(plan_id, user_id) REFERENCES study_plans (id, user_id) ON DELETE SET NULL (plan_id),
    CONSTRAINT fk_study_tasks_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_study_tasks_id_user_id UNIQUE (id, user_id)
);

CREATE INDEX ix_study_tasks_plan ON study_tasks (plan_id);

CREATE INDEX ix_study_tasks_user_day_status ON study_tasks (user_id, scheduled_date, status);

CREATE TABLE user_knowledge_states (
    knowledge_point_id BIGINT NOT NULL,
    mastery_score NUMERIC(5, 2) DEFAULT '0' NOT NULL,
    practice_count INTEGER DEFAULT '0' NOT NULL,
    wrong_count INTEGER DEFAULT '0' NOT NULL,
    last_studied_at TIMESTAMP WITH TIME ZONE,
    last_reviewed_at TIMESTAMP WITH TIME ZONE,
    ai_evaluation TEXT,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    CONSTRAINT pk_user_knowledge_states PRIMARY KEY (id),
    CONSTRAINT ck_user_knowledge_states_mastery CHECK (mastery_score BETWEEN 0 AND 100),
    CONSTRAINT ck_user_knowledge_states_counts CHECK (practice_count >= 0 AND wrong_count >= 0),
    CONSTRAINT fk_user_knowledge_states_knowledge_point_id_knowledge_points FOREIGN KEY(knowledge_point_id, user_id) REFERENCES knowledge_points (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_user_knowledge_states_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT uq_user_knowledge_states_knowledge_point_id UNIQUE (knowledge_point_id)
);

CREATE INDEX ix_knowledge_states_user_mastery ON user_knowledge_states (user_id, mastery_score);

CREATE TABLE chat_messages (
    session_id BIGINT NOT NULL,
    role VARCHAR(16) NOT NULL,
    mode_used VARCHAR(16) NOT NULL,
    content TEXT NOT NULL,
    cropped_image_path TEXT,
    citations JSONB DEFAULT '[]'::jsonb NOT NULL,
    tool_calls JSONB DEFAULT '[]'::jsonb NOT NULL,
    id BIGSERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_chat_messages PRIMARY KEY (id),
    CONSTRAINT ck_chat_messages_mode CHECK (mode_used IN ('rag','general')),
    CONSTRAINT ck_chat_messages_role CHECK (role IN ('user','assistant')),
    CONSTRAINT fk_chat_messages_session_id_chat_sessions FOREIGN KEY(session_id) REFERENCES chat_sessions (id) ON DELETE CASCADE
);

CREATE INDEX ix_chat_messages_session_id_id ON chat_messages (session_id, id);

CREATE TABLE focus_sessions (
    task_id BIGINT,
    planned_minutes INTEGER NOT NULL,
    actual_seconds INTEGER DEFAULT '0' NOT NULL,
    status VARCHAR(16) DEFAULT 'running' NOT NULL,
    started_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    ended_at TIMESTAMP WITH TIME ZONE,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    CONSTRAINT pk_focus_sessions PRIMARY KEY (id),
    CONSTRAINT ck_focus_sessions_end_state CHECK ((status = 'running') = (ended_at IS NULL)),
    CONSTRAINT ck_focus_sessions_status CHECK (status IN ('running','completed','aborted')),
    CONSTRAINT ck_focus_sessions_time_order CHECK (ended_at >= started_at),
    CONSTRAINT ck_focus_sessions_duration CHECK (planned_minutes > 0 AND actual_seconds >= 0),
    CONSTRAINT fk_focus_sessions_task_id_study_tasks FOREIGN KEY(task_id, user_id) REFERENCES study_tasks (id, user_id) ON DELETE SET NULL (task_id),
    CONSTRAINT fk_focus_sessions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_focus_sessions_user_time ON focus_sessions (user_id, started_at);

CREATE UNIQUE INDEX uq_focus_sessions_running_user ON focus_sessions (user_id) WHERE status = 'running';

CREATE TABLE question_attempts (
    question_id BIGINT NOT NULL,
    paper_id BIGINT,
    user_answer TEXT NOT NULL,
    is_correct BOOLEAN,
    score_awarded NUMERIC(9, 2),
    ai_feedback TEXT,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_question_attempts PRIMARY KEY (id),
    CONSTRAINT ck_question_attempts_score CHECK (score_awarded >= 0),
    CONSTRAINT fk_question_attempts_paper_id_exam_papers FOREIGN KEY(paper_id, user_id) REFERENCES exam_papers (id, user_id) ON DELETE SET NULL (paper_id),
    CONSTRAINT fk_question_attempts_question_id_questions FOREIGN KEY(question_id, user_id) REFERENCES questions (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_question_attempts_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_attempts_user_paper ON question_attempts (user_id, paper_id);

CREATE INDEX ix_attempts_user_question ON question_attempts (user_id, question_id, created_at);

CREATE TABLE wrong_questions (
    question_id BIGINT,
    knowledge_point_id BIGINT,
    question_snapshot JSONB NOT NULL,
    user_wrong_answer TEXT,
    error_type VARCHAR(64),
    wrong_count INTEGER DEFAULT '1' NOT NULL,
    review_count INTEGER DEFAULT '0' NOT NULL,
    is_mastered BOOLEAN DEFAULT false NOT NULL,
    last_wrong_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    id BIGSERIAL NOT NULL,
    user_id BIGINT NOT NULL,
    CONSTRAINT pk_wrong_questions PRIMARY KEY (id),
    CONSTRAINT ck_wrong_questions_snapshot CHECK (jsonb_typeof(question_snapshot) = 'object'),
    CONSTRAINT ck_wrong_questions_counts CHECK (wrong_count >= 1 AND review_count >= 0),
    CONSTRAINT fk_wrong_questions_knowledge_point_id_knowledge_points FOREIGN KEY(knowledge_point_id, user_id) REFERENCES knowledge_points (id, user_id) ON DELETE SET NULL (knowledge_point_id),
    CONSTRAINT fk_wrong_questions_question_id_questions FOREIGN KEY(question_id, user_id) REFERENCES questions (id, user_id) ON DELETE SET NULL (question_id),
    CONSTRAINT fk_wrong_questions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_wrong_questions_user_mastered_time ON wrong_questions (user_id, is_mastered, last_wrong_at);

CREATE INDEX ix_wrong_questions_user_point ON wrong_questions (user_id, knowledge_point_id);

CREATE UNIQUE INDEX uq_wrong_questions_user_question ON wrong_questions (user_id, question_id) WHERE question_id IS NOT NULL;

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

-- Running upgrade 0001 -> 0002

CREATE FUNCTION touch_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.updated_at := clock_timestamp();
            RETURN NEW;
        END;
        $$;

CREATE TRIGGER update_timestamp BEFORE UPDATE ON user_profiles
            FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

CREATE TRIGGER update_timestamp BEFORE UPDATE ON documents
            FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

CREATE TRIGGER update_timestamp BEFORE UPDATE ON notes
            FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

CREATE TRIGGER update_timestamp BEFORE UPDATE ON chat_sessions
            FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

CREATE TRIGGER update_timestamp BEFORE UPDATE ON exam_infos
            FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

CREATE TRIGGER update_timestamp BEFORE UPDATE ON grad_school_infos
            FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

CREATE FUNCTION check_folders_tree() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                PERFORM 1 FROM users WHERE id = NEW.user_id FOR NO KEY UPDATE;
                IF EXISTS (
                    WITH RECURSIVE ancestors AS (
                        SELECT id, parent_id FROM folders
                        WHERE id = NEW.parent_id AND user_id = NEW.user_id
                        UNION
                        SELECT p.id, p.parent_id FROM folders p
                        JOIN ancestors a ON p.id = a.parent_id
                        WHERE p.user_id = NEW.user_id
                    ) SELECT 1 FROM ancestors WHERE id = NEW.id
                ) THEN
                    RAISE EXCEPTION 'folders hierarchy cannot contain a cycle'
                        USING ERRCODE = '23514', CONSTRAINT = 'ck_folders_acyclic';
                END IF;
                RETURN NULL;
            END;
            $$;

CREATE TRIGGER reject_cycle AFTER INSERT OR UPDATE OF parent_id, user_id ON folders
            FOR EACH ROW WHEN (NEW.parent_id IS NOT NULL)
            EXECUTE FUNCTION check_folders_tree();

CREATE FUNCTION check_knowledge_points_tree() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                PERFORM 1 FROM users WHERE id = NEW.user_id FOR NO KEY UPDATE;
                IF EXISTS (
                    WITH RECURSIVE ancestors AS (
                        SELECT id, parent_id FROM knowledge_points
                        WHERE id = NEW.parent_id AND user_id = NEW.user_id
                        UNION
                        SELECT p.id, p.parent_id FROM knowledge_points p
                        JOIN ancestors a ON p.id = a.parent_id
                        WHERE p.user_id = NEW.user_id
                    ) SELECT 1 FROM ancestors WHERE id = NEW.id
                ) THEN
                    RAISE EXCEPTION 'knowledge_points hierarchy cannot contain a cycle'
                        USING ERRCODE = '23514', CONSTRAINT = 'ck_knowledge_points_acyclic';
                END IF;
                RETURN NULL;
            END;
            $$;

CREATE TRIGGER reject_cycle AFTER INSERT OR UPDATE OF parent_id, user_id ON knowledge_points
            FOR EACH ROW WHEN (NEW.parent_id IS NOT NULL)
            EXECUTE FUNCTION check_knowledge_points_tree();

CREATE FUNCTION derive_chunk_folder() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            SELECT folder_id INTO NEW.folder_id FROM documents
            WHERE id = NEW.document_id AND user_id = NEW.user_id FOR SHARE;
            RETURN NEW;
        END;
        $$;

CREATE TRIGGER set_chunk_folder
        BEFORE INSERT OR UPDATE OF document_id, user_id, folder_id ON document_chunks
        FOR EACH ROW EXECUTE FUNCTION derive_chunk_folder();

CREATE FUNCTION move_document_chunks() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            UPDATE document_chunks SET folder_id = NEW.folder_id
            WHERE document_id = NEW.id AND user_id = NEW.user_id;
            RETURN NULL;
        END;
        $$;

CREATE TRIGGER sync_chunk_folder AFTER UPDATE OF folder_id ON documents
        FOR EACH ROW WHEN (OLD.folder_id IS DISTINCT FROM NEW.folder_id)
        EXECUTE FUNCTION move_document_chunks();

UPDATE document_chunks c SET folder_id = d.folder_id FROM documents d
        WHERE c.document_id = d.id AND c.folder_id IS DISTINCT FROM d.folder_id;

UPDATE alembic_version SET version_num='0002' WHERE alembic_version.version_num = '0001';

-- Running upgrade 0002 -> 0003

COMMENT ON TABLE users IS '用户账号';

COMMENT ON COLUMN users.username IS '登录用户名';

COMMENT ON COLUMN users.email IS '邮箱，已填写时唯一';

COMMENT ON COLUMN users.password_hash IS '密码哈希值';

COMMENT ON COLUMN users.is_active IS '账号是否启用';

COMMENT ON COLUMN users.id IS '记录主键';

COMMENT ON COLUMN users.created_at IS '创建时间';

COMMENT ON TABLE user_profiles IS '学习目标、讲解偏好与伴学记忆';

COMMENT ON COLUMN user_profiles.user_id IS '用户主键，每个账号至多一份画像';

COMMENT ON COLUMN user_profiles.target_exam_type IS '当前学习或备考目标';

COMMENT ON COLUMN user_profiles.target_exam_date IS '目标考试日期';

COMMENT ON COLUMN user_profiles.target_subjects IS '目标科目列表';

COMMENT ON COLUMN user_profiles.preferred_style IS '偏好的讲解方式';

COMMENT ON COLUMN user_profiles.daily_study_minutes IS '每日可用学习时长，单位为分钟';

COMMENT ON COLUMN user_profiles.agent_memory_notes IS '学习画像与薄弱点摘要';

COMMENT ON COLUMN user_profiles.updated_at IS '最近更新时间';

COMMENT ON TABLE folders IS '用户资料的多级文件夹';

COMMENT ON COLUMN folders.parent_id IS '上级文件夹，根目录下为空';

COMMENT ON COLUMN folders.name IS '文件夹名称，同一用户同级唯一';

COMMENT ON COLUMN folders.sort_order IS '同级显示顺序';

COMMENT ON COLUMN folders.id IS '记录主键';

COMMENT ON COLUMN folders.user_id IS '所属用户';

COMMENT ON COLUMN folders.created_at IS '创建时间';

COMMENT ON TABLE documents IS '上传文档及解析与索引状态';

COMMENT ON COLUMN documents.folder_id IS '所在文件夹，根目录下为空';

COMMENT ON COLUMN documents.file_name IS '原始文件名';

COMMENT ON COLUMN documents.file_type IS '文件类型，支持 pdf、docx、md';

COMMENT ON COLUMN documents.file_size IS '原文件字节数';

COMMENT ON COLUMN documents.storage_path IS '原始文件存储路径';

COMMENT ON COLUMN documents.parsed_md_path IS '解析后 Markdown 存储路径';

COMMENT ON COLUMN documents.page_count IS '文档页数';

COMMENT ON COLUMN documents.is_indexed IS '是否允许加入资料检索';

COMMENT ON COLUMN documents.parse_status IS '处理状态，依次为 uploaded、parsing、indexing、ready，失败为 failed';

COMMENT ON COLUMN documents.error_msg IS '最近一次解析或索引失败的原因';

COMMENT ON COLUMN documents.id IS '记录主键';

COMMENT ON COLUMN documents.user_id IS '所属用户';

COMMENT ON COLUMN documents.created_at IS '创建时间';

COMMENT ON COLUMN documents.updated_at IS '最近更新时间';

COMMENT ON TABLE notes IS 'Markdown 笔记、复习总结和错题归纳';

COMMENT ON COLUMN notes.folder_id IS '所在文件夹，根目录下为空';

COMMENT ON COLUMN notes.document_id IS '同步到检索索引的文档 ID，可为空';

COMMENT ON COLUMN notes.title IS '笔记标题';

COMMENT ON COLUMN notes.content_md IS 'Markdown 笔记正文';

COMMENT ON COLUMN notes.note_type IS '笔记类型，general 普通、review_summary 复习、wrong_summary 错题';

COMMENT ON COLUMN notes.id IS '记录主键';

COMMENT ON COLUMN notes.user_id IS '所属用户';

COMMENT ON COLUMN notes.created_at IS '创建时间';

COMMENT ON COLUMN notes.updated_at IS '最近更新时间';

COMMENT ON TABLE document_chunks IS '可追溯到原文页码的文本切片与检索向量';

COMMENT ON COLUMN document_chunks.document_id IS '来源文档';

COMMENT ON COLUMN document_chunks.folder_id IS '从来源文档同步的文件夹 ID';

COMMENT ON COLUMN document_chunks.chunk_index IS '文档内切片序号，从 0 开始';

COMMENT ON COLUMN document_chunks.page_no IS '原文页码，从 1 开始，无固定分页时可为空';

COMMENT ON COLUMN document_chunks.heading IS '章节标题路径';

COMMENT ON COLUMN document_chunks.content IS '切片原文';

COMMENT ON COLUMN document_chunks.tsv IS '标题和正文自动生成的全文检索列';

COMMENT ON COLUMN document_chunks.embedding IS 'BGE-M3 1024 维向量，按余弦距离检索';

COMMENT ON COLUMN document_chunks.metadata IS '切片扩展元数据';

COMMENT ON COLUMN document_chunks.id IS '记录主键';

COMMENT ON COLUMN document_chunks.user_id IS '所属用户';

COMMENT ON COLUMN document_chunks.created_at IS '创建时间';

COMMENT ON TABLE pdf_highlights IS 'PDF 划词高亮与批注';

COMMENT ON COLUMN pdf_highlights.document_id IS '被标注的文档';

COMMENT ON COLUMN pdf_highlights.page_no IS '标注页码，从 1 开始';

COMMENT ON COLUMN pdf_highlights.selected_text IS '选中的原文';

COMMENT ON COLUMN pdf_highlights.rects IS '相对于页面宽高的归一化矩形列表';

COMMENT ON COLUMN pdf_highlights.color IS '高亮颜色';

COMMENT ON COLUMN pdf_highlights.comment IS '用户批注';

COMMENT ON COLUMN pdf_highlights.id IS '记录主键';

COMMENT ON COLUMN pdf_highlights.user_id IS '所属用户';

COMMENT ON COLUMN pdf_highlights.created_at IS '创建时间';

COMMENT ON TABLE chat_sessions IS '主伴学助手的会话与检索范围';

COMMENT ON COLUMN chat_sessions.title IS '会话标题';

COMMENT ON COLUMN chat_sessions.thread_id IS '主伴学检查点线程 ID，禁止使用批改前缀';

COMMENT ON COLUMN chat_sessions.default_mode IS '默认模式，rag 资料增强、general 通用问答';

COMMENT ON COLUMN chat_sessions.scope_folder_id IS '限定检索文件夹，覆盖所有子目录';

COMMENT ON COLUMN chat_sessions.scope_document_id IS '限定检索文档，两个范围均为空时查询全部资料';

COMMENT ON COLUMN chat_sessions.id IS '记录主键';

COMMENT ON COLUMN chat_sessions.user_id IS '所属用户';

COMMENT ON COLUMN chat_sessions.created_at IS '创建时间';

COMMENT ON COLUMN chat_sessions.updated_at IS '最近更新时间';

COMMENT ON TABLE chat_messages IS '伴学消息、引用证据与工具调用记录';

COMMENT ON COLUMN chat_messages.session_id IS '所属伴学会话';

COMMENT ON COLUMN chat_messages.role IS '消息角色，user 用户或 assistant 助手';

COMMENT ON COLUMN chat_messages.mode_used IS '本轮实际使用的问答模式';

COMMENT ON COLUMN chat_messages.content IS '消息正文';

COMMENT ON COLUMN chat_messages.cropped_image_path IS '框选截图存储路径';

COMMENT ON COLUMN chat_messages.citations IS '原文引用列表，包含文档、页码和片段';

COMMENT ON COLUMN chat_messages.tool_calls IS '工具调用记录列表';

COMMENT ON COLUMN chat_messages.id IS '记录主键';

COMMENT ON COLUMN chat_messages.created_at IS '创建时间';

COMMENT ON TABLE knowledge_points IS '用户的层级知识点目录';

COMMENT ON COLUMN knowledge_points.folder_id IS '关联资料文件夹';

COMMENT ON COLUMN knowledge_points.parent_id IS '上级知识点';

COMMENT ON COLUMN knowledge_points.name IS '知识点名称';

COMMENT ON COLUMN knowledge_points.subject IS '所属科目';

COMMENT ON COLUMN knowledge_points.description IS '知识点说明';

COMMENT ON COLUMN knowledge_points.related_doc_ids IS '相关文档 ID 列表，读取时按当前用户过滤';

COMMENT ON COLUMN knowledge_points.id IS '记录主键';

COMMENT ON COLUMN knowledge_points.user_id IS '所属用户';

COMMENT ON TABLE user_knowledge_states IS '知识点掌握度与学习统计';

COMMENT ON COLUMN user_knowledge_states.knowledge_point_id IS '知识点，每个知识点至多一条当前状态';

COMMENT ON COLUMN user_knowledge_states.mastery_score IS '掌握度百分数，范围为 0 至 100';

COMMENT ON COLUMN user_knowledge_states.practice_count IS '累计练习次数';

COMMENT ON COLUMN user_knowledge_states.wrong_count IS '累计出错次数';

COMMENT ON COLUMN user_knowledge_states.last_studied_at IS '最近学习时间';

COMMENT ON COLUMN user_knowledge_states.last_reviewed_at IS '最近复习时间';

COMMENT ON COLUMN user_knowledge_states.ai_evaluation IS 'AI 薄弱点分析和建议';

COMMENT ON COLUMN user_knowledge_states.id IS '记录主键';

COMMENT ON COLUMN user_knowledge_states.user_id IS '所属用户';

COMMENT ON TABLE questions IS '个人结构化题库';

COMMENT ON COLUMN questions.knowledge_point_id IS '关联知识点';

COMMENT ON COLUMN questions.question_type IS '题型，single 单选、multiple 多选、judge 判断、short 简答、calc 计算';

COMMENT ON COLUMN questions.difficulty IS '难度，easy、medium 或 hard';

COMMENT ON COLUMN questions.stem_md IS 'Markdown 题干';

COMMENT ON COLUMN questions.options IS '题目选项';

COMMENT ON COLUMN questions.correct_answer IS '参考答案';

COMMENT ON COLUMN questions.explanation_md IS 'Markdown 解析';

COMMENT ON COLUMN questions.source_type IS '题目来源，ai_gen 生成或 homework 作业';

COMMENT ON COLUMN questions.id IS '记录主键';

COMMENT ON COLUMN questions.user_id IS '所属用户';

COMMENT ON COLUMN questions.created_at IS '创建时间';

COMMENT ON TABLE exam_papers IS '测试卷及提交成绩';

COMMENT ON COLUMN exam_papers.title IS '试卷标题';

COMMENT ON COLUMN exam_papers.subject IS '考试科目';

COMMENT ON COLUMN exam_papers.items IS '按顺序保存题目 ID 和每题分值';

COMMENT ON COLUMN exam_papers.total_score IS '试卷总分';

COMMENT ON COLUMN exam_papers.obtained_score IS '实际得分，待批改时可为空';

COMMENT ON COLUMN exam_papers.status IS '试卷状态，draft 草稿或 completed 已完成';

COMMENT ON COLUMN exam_papers.submitted_at IS '交卷时间';

COMMENT ON COLUMN exam_papers.id IS '记录主键';

COMMENT ON COLUMN exam_papers.user_id IS '所属用户';

COMMENT ON COLUMN exam_papers.created_at IS '创建时间';

COMMENT ON TABLE question_attempts IS '在线练习和试卷的逐题作答记录';

COMMENT ON COLUMN question_attempts.question_id IS '作答题目';

COMMENT ON COLUMN question_attempts.paper_id IS '所属试卷，独立练习时为空';

COMMENT ON COLUMN question_attempts.user_answer IS '学生提交的答案';

COMMENT ON COLUMN question_attempts.is_correct IS '判分结果，未判分时可为空';

COMMENT ON COLUMN question_attempts.score_awarded IS '本次得分';

COMMENT ON COLUMN question_attempts.ai_feedback IS '本次作答的 AI 反馈';

COMMENT ON COLUMN question_attempts.id IS '记录主键';

COMMENT ON COLUMN question_attempts.user_id IS '所属用户';

COMMENT ON COLUMN question_attempts.created_at IS '创建时间';

COMMENT ON TABLE wrong_questions IS '练习错题及作业错题快照';

COMMENT ON COLUMN wrong_questions.question_id IS '来源题库 ID，外部作业可为空';

COMMENT ON COLUMN wrong_questions.knowledge_point_id IS '关联知识点';

COMMENT ON COLUMN wrong_questions.question_snapshot IS '原题、答案和解析快照';

COMMENT ON COLUMN wrong_questions.user_wrong_answer IS '学生的错误答案';

COMMENT ON COLUMN wrong_questions.error_type IS '错因分类';

COMMENT ON COLUMN wrong_questions.wrong_count IS '累计出错次数';

COMMENT ON COLUMN wrong_questions.review_count IS '复习次数';

COMMENT ON COLUMN wrong_questions.is_mastered IS '是否已掌握';

COMMENT ON COLUMN wrong_questions.last_wrong_at IS '最近一次出错时间';

COMMENT ON COLUMN wrong_questions.id IS '记录主键';

COMMENT ON COLUMN wrong_questions.user_id IS '所属用户';

COMMENT ON TABLE homework_submissions IS '隔离式视觉批改任务';

COMMENT ON COLUMN homework_submissions.title IS '作业标题';

COMMENT ON COLUMN homework_submissions.subject IS '作业科目';

COMMENT ON COLUMN homework_submissions.grading_thread_id IS '数据库生成的独立批改线程 ID，格式为 grading 加冒号和批次 ID';

COMMENT ON COLUMN homework_submissions.files IS '上传的作业图片或 PDF 文件列表';

COMMENT ON COLUMN homework_submissions.status IS '批改状态，pending、grading、completed 或 failed';

COMMENT ON COLUMN homework_submissions.total_questions IS '本批次题目总数';

COMMENT ON COLUMN homework_submissions.wrong_count IS '本批次错题数';

COMMENT ON COLUMN homework_submissions.overall_comment IS '整体评价';

COMMENT ON COLUMN homework_submissions.id IS '记录主键';

COMMENT ON COLUMN homework_submissions.user_id IS '所属用户';

COMMENT ON COLUMN homework_submissions.created_at IS '创建时间';

COMMENT ON TABLE homework_grading_items IS '作业逐题判分、圈错坐标与解析';

COMMENT ON COLUMN homework_grading_items.submission_id IS '所属批改批次';

COMMENT ON COLUMN homework_grading_items.file_index IS '批次内文件序号，从 0 开始';

COMMENT ON COLUMN homework_grading_items.page_no IS '原始文件页码，从 1 开始';

COMMENT ON COLUMN homework_grading_items.question_no IS '题号或小题号';

COMMENT ON COLUMN homework_grading_items.judgment IS '判分结论，correct 正确、wrong 错误、partial 部分正确';

COMMENT ON COLUMN homework_grading_items.bbox IS '原图归一化坐标 [x0,y0,x1,y1]，范围 0 至 1';

COMMENT ON COLUMN homework_grading_items.confidence IS '模型置信度，范围 0 至 1';

COMMENT ON COLUMN homework_grading_items.needs_review IS '是否需要人工复核';

COMMENT ON COLUMN homework_grading_items.error_type IS '错因分类';

COMMENT ON COLUMN homework_grading_items.short_comment IS '原图标注旁的简短批注';

COMMENT ON COLUMN homework_grading_items.detailed_explanation IS '逐题详细解析';

COMMENT ON COLUMN homework_grading_items.ocr_question_text IS '识别的题干';

COMMENT ON COLUMN homework_grading_items.student_answer_text IS '识别的学生答案';

COMMENT ON COLUMN homework_grading_items.knowledge_point_id IS '关联知识点';

COMMENT ON COLUMN homework_grading_items.saved_to_wrong_book IS '是否已写入错题本';

COMMENT ON COLUMN homework_grading_items.id IS '记录主键';

COMMENT ON COLUMN homework_grading_items.user_id IS '所属用户';

COMMENT ON COLUMN homework_grading_items.created_at IS '创建时间';

COMMENT ON TABLE study_plans IS '阶段、周和日学习计划';

COMMENT ON COLUMN study_plans.title IS '计划标题';

COMMENT ON COLUMN study_plans.plan_scope IS '计划粒度，daily 日、weekly 周、stage 阶段';

COMMENT ON COLUMN study_plans.start_date IS '计划开始日期';

COMMENT ON COLUMN study_plans.end_date IS '计划结束日期';

COMMENT ON COLUMN study_plans.input_snapshot IS '生成计划时的掌握度、错题和历史完成率等依据';

COMMENT ON COLUMN study_plans.content_md IS 'Markdown 计划正文';

COMMENT ON COLUMN study_plans.completion_rate IS '完成率百分数，范围 0 至 100';

COMMENT ON COLUMN study_plans.status IS '计划状态，active 生效或 archived 归档';

COMMENT ON COLUMN study_plans.id IS '记录主键';

COMMENT ON COLUMN study_plans.user_id IS '所属用户';

COMMENT ON COLUMN study_plans.created_at IS '创建时间';

COMMENT ON TABLE study_tasks IS '每日待办与学习任务';

COMMENT ON COLUMN study_tasks.plan_id IS '来源学习计划，独立任务可为空';

COMMENT ON COLUMN study_tasks.knowledge_point_id IS '关联知识点';

COMMENT ON COLUMN study_tasks.title IS '任务标题';

COMMENT ON COLUMN study_tasks.scheduled_date IS '计划执行日期';

COMMENT ON COLUMN study_tasks.estimated_minutes IS '预计学习分钟数';

COMMENT ON COLUMN study_tasks.status IS '任务状态，todo 待办、in_progress 进行中、done 完成';

COMMENT ON COLUMN study_tasks.created_by IS '创建来源，user 用户、plan 计划或 agent 助手';

COMMENT ON COLUMN study_tasks.completed_at IS '实际完成时间';

COMMENT ON COLUMN study_tasks.id IS '记录主键';

COMMENT ON COLUMN study_tasks.user_id IS '所属用户';

COMMENT ON TABLE focus_sessions IS '番茄钟计时与专注历史';

COMMENT ON COLUMN focus_sessions.task_id IS '关联待办，独立计时可为空';

COMMENT ON COLUMN focus_sessions.planned_minutes IS '计划专注分钟数';

COMMENT ON COLUMN focus_sessions.actual_seconds IS '实际专注秒数';

COMMENT ON COLUMN focus_sessions.status IS '计时状态，running 进行中、completed 完成、aborted 中止';

COMMENT ON COLUMN focus_sessions.started_at IS '计时开始时间';

COMMENT ON COLUMN focus_sessions.ended_at IS '计时结束时间';

COMMENT ON COLUMN focus_sessions.id IS '记录主键';

COMMENT ON COLUMN focus_sessions.user_id IS '所属用户';

COMMENT ON TABLE exam_infos IS '考试日程与官方信息';

COMMENT ON COLUMN exam_infos.exam_code IS '唯一考试代码';

COMMENT ON COLUMN exam_infos.exam_name IS '考试名称';

COMMENT ON COLUMN exam_infos.description IS '考试简介';

COMMENT ON COLUMN exam_infos.subjects IS '考试科目列表';

COMMENT ON COLUMN exam_infos.timeline IS '报名、准考证、考试和查分等节点';

COMMENT ON COLUMN exam_infos.next_exam_date IS '下次考试日期，未公布时为空';

COMMENT ON COLUMN exam_infos.official_links IS '官方报名和资料链接';

COMMENT ON COLUMN exam_infos.id IS '记录主键';

COMMENT ON COLUMN exam_infos.updated_at IS '最近更新时间';

COMMENT ON TABLE grad_school_infos IS '考研院校专业与年度招生信息';

COMMENT ON COLUMN grad_school_infos.school_name IS '院校名称';

COMMENT ON COLUMN grad_school_infos.college_name IS '学院名称';

COMMENT ON COLUMN grad_school_infos.major_code IS '专业代码，保留前导零';

COMMENT ON COLUMN grad_school_infos.major_name IS '专业名称';

COMMENT ON COLUMN grad_school_infos.exam_subjects IS '考试科目列表';

COMMENT ON COLUMN grad_school_infos.year IS '招生年度';

COMMENT ON COLUMN grad_school_infos.enroll_count IS '招生人数，未公布时为空';

COMMENT ON COLUMN grad_school_infos.retest_score_line IS '复试分数线及单科要求';

COMMENT ON COLUMN grad_school_infos.min_admit_score IS '最低录取分数，未公布时为空';

COMMENT ON COLUMN grad_school_infos.avg_admit_score IS '平均录取分数，未公布时为空';

COMMENT ON COLUMN grad_school_infos.ratio_note IS '报录比及统计口径说明';

COMMENT ON COLUMN grad_school_infos.source_url IS '官方数据来源链接';

COMMENT ON COLUMN grad_school_infos.id IS '记录主键';

COMMENT ON COLUMN grad_school_infos.updated_at IS '最近更新时间';

UPDATE alembic_version SET version_num='0003' WHERE alembic_version.version_num = '0002';

-- Running upgrade 0003 -> 0004

CREATE FUNCTION kw_search_text(input_text text) RETURNS text
        LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS $$
            SELECT regexp_replace(input_text COLLATE "C", '([㐀-䶿一-鿿])', ' \1 ', 'g')
        $$;

CREATE FUNCTION kw_search_query(input_text text) RETURNS tsquery
        LANGUAGE plpgsql IMMUTABLE STRICT PARALLEL SAFE AS $$
        DECLARE
            term text;
            part tsquery;
            result tsquery;
        BEGIN
            IF input_text COLLATE "C" !~ '[㐀-䶿一-鿿]' THEN
                RETURN plainto_tsquery('simple', input_text);
            END IF;
            -- Match a Chinese term as an ordered phrase. Combine distinct terms with AND.
            FOREACH term IN ARRAY regexp_split_to_array(btrim(input_text), '\s+') LOOP
                part := phraseto_tsquery('simple', kw_search_text(term));
                IF numnode(part) > 0 THEN
                    result := CASE WHEN result IS NULL THEN part ELSE result && part END;
                END IF;
            END LOOP;
            RETURN result;
        END;
        $$;

DROP INDEX idx_chunks_tsv_gin;

ALTER TABLE document_chunks DROP COLUMN tsv;

ALTER TABLE document_chunks ADD COLUMN tsv tsvector
        GENERATED ALWAYS AS (to_tsvector('simple', kw_search_text(coalesce(heading, '') || ' ' || content))) STORED NOT NULL;

CREATE INDEX idx_chunks_tsv_gin ON document_chunks USING gin (tsv);

COMMENT ON COLUMN document_chunks.tsv IS '标题和正文自动生成的全文检索列';

UPDATE alembic_version SET version_num='0004' WHERE alembic_version.version_num = '0003';

-- Running upgrade 0004 -> 0005

ALTER TABLE study_tasks ADD COLUMN created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL;

COMMENT ON COLUMN study_tasks.created_at IS '创建时间';

ALTER TABLE grad_school_infos ALTER COLUMN exam_subjects DROP NOT NULL;

ALTER TABLE grad_school_infos ALTER COLUMN exam_subjects DROP DEFAULT;

ALTER TABLE grad_school_infos ALTER COLUMN exam_subjects TYPE TEXT USING NULLIF(exam_subjects, '[]'::jsonb)::text;

COMMENT ON COLUMN grad_school_infos.exam_subjects IS '院校公布的考试科目及选考要求';

UPDATE alembic_version SET version_num='0005' WHERE alembic_version.version_num = '0004';

-- Running upgrade 0005 -> 0006

ALTER TABLE users ADD COLUMN auth_version BIGINT DEFAULT '0' NOT NULL;

COMMENT ON COLUMN users.auth_version IS '登录凭证版本，改密或退出时递增';

UPDATE alembic_version SET version_num='0006' WHERE alembic_version.version_num = '0005';

-- Running upgrade 0006 -> 0007

ALTER TABLE homework_submissions ADD COLUMN processed_pages INTEGER DEFAULT '0' NOT NULL;

COMMENT ON COLUMN homework_submissions.processed_pages IS '已校验并保存的作业页数';

ALTER TABLE homework_submissions ADD CONSTRAINT ck_homework_submissions_processed_pages CHECK (processed_pages >= 0);

ALTER TABLE homework_grading_items ADD COLUMN reference_answer TEXT;

COMMENT ON COLUMN homework_grading_items.reference_answer IS '批改参考答案';

UPDATE alembic_version SET version_num='0007' WHERE alembic_version.version_num = '0006';

-- Running upgrade 0007 -> 0008

ALTER TABLE exam_infos ADD COLUMN checked_on DATE;

COMMENT ON COLUMN exam_infos.checked_on IS '公告核对日期';

ALTER TABLE grad_school_infos ADD COLUMN checked_on DATE;

COMMENT ON COLUMN grad_school_infos.checked_on IS '公告核对日期';

ALTER TABLE exam_infos ADD COLUMN cycle VARCHAR(120);

COMMENT ON COLUMN exam_infos.cycle IS '考试年度、批次或适用地区';

ALTER TABLE grad_school_infos ADD COLUMN study_type VARCHAR(80);

COMMENT ON COLUMN grad_school_infos.study_type IS '培养方式和招生类别';

ALTER TABLE grad_school_infos ADD COLUMN count_note VARCHAR(255);

COMMENT ON COLUMN grad_school_infos.count_note IS '人数与分数统计口径';

ALTER TABLE grad_school_infos ADD COLUMN official_links JSONB DEFAULT '[]'::jsonb NOT NULL;

COMMENT ON COLUMN grad_school_infos.official_links IS '招生目录与复试线等补充来源';

ALTER TABLE grad_school_infos ADD CONSTRAINT uq_grad_school_program UNIQUE NULLS NOT DISTINCT (school_name, college_name, major_code, major_name, year, study_type);

UPDATE alembic_version SET version_num='0008' WHERE alembic_version.version_num = '0007';

-- Running upgrade 0008 -> 0009

ALTER TABLE user_profiles ADD COLUMN answer_detail VARCHAR(16);

COMMENT ON COLUMN user_profiles.answer_detail IS '学生选定的讲解详略程度';

ALTER TABLE user_profiles ADD COLUMN stage_report JSONB DEFAULT '{}'::jsonb NOT NULL;

COMMENT ON COLUMN user_profiles.stage_report IS '最近一次阶段评价和生成依据';

ALTER TABLE user_profiles ADD CONSTRAINT ck_user_profiles_answer_detail CHECK (answer_detail IN ('简短','适中','详细'));

ALTER TABLE user_profiles ADD CONSTRAINT ck_user_profiles_stage_report_object CHECK (jsonb_typeof(stage_report) = 'object');

UPDATE alembic_version SET version_num='0009' WHERE alembic_version.version_num = '0008';

-- Running upgrade 0009 -> 0010

ALTER TABLE chat_sessions ADD COLUMN scope_limited BOOLEAN DEFAULT false NOT NULL;

COMMENT ON COLUMN chat_sessions.scope_limited IS '最近一次资料问答是否限定范围，原范围删除后仍保留此标记';

ALTER TABLE chat_sessions DISABLE TRIGGER update_timestamp;

UPDATE chat_sessions SET scope_limited = true WHERE scope_folder_id IS NOT NULL OR scope_document_id IS NOT NULL;

ALTER TABLE chat_sessions ENABLE TRIGGER update_timestamp;

COMMENT ON COLUMN chat_sessions.scope_document_id IS '限定检索文档，范围失效时需用户重新选择';

UPDATE alembic_version SET version_num='0010' WHERE alembic_version.version_num = '0009';

COMMIT;
