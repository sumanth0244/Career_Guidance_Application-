"""Initial schema creation

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def _enum_type(is_postgres: bool, *values: str, name: str):
    if is_postgres:
        return postgresql.ENUM(*values, name=name, create_type=False)
    return sa.Enum(*values, name=name)


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == 'postgresql'

    if is_postgres:
        postgresql.ENUM('linkedin', 'github', 'resume', 'student', name='sourcetype').create(bind, checkfirst=True)
        postgresql.ENUM('pending', 'verified', 'conflict', 'rejected', name='verificationstatus').create(bind, checkfirst=True)
        postgresql.ENUM('high', 'medium', 'low', name='confidencelevel').create(bind, checkfirst=True)
        postgresql.ENUM(
            'personal', 'academic', 'technical_skills', 'projects', 'experience',
            'certifications', 'achievements', 'career_preferences', 'additional',
            name='profilesection'
        ).create(bind, checkfirst=True)
        postgresql.ENUM('ai', 'student', 'system', name='messagerole').create(bind, checkfirst=True)
        postgresql.ENUM('active', 'completed', 'paused', 'abandoned', name='conversationstatus').create(bind, checkfirst=True)

    source_type = _enum_type(is_postgres, 'linkedin', 'github', 'resume', 'student', name='sourcetype')
    verification_status = _enum_type(is_postgres, 'pending', 'verified', 'conflict', 'rejected', name='verificationstatus')
    confidence_level = _enum_type(is_postgres, 'high', 'medium', 'low', name='confidencelevel')
    profile_section = _enum_type(
        is_postgres,
        'personal', 'academic', 'technical_skills', 'projects', 'experience',
        'certifications', 'achievements', 'career_preferences', 'additional',
        name='profilesection'
    )
    message_role = _enum_type(is_postgres, 'ai', 'student', 'system', name='messagerole')
    conversation_status = _enum_type(is_postgres, 'active', 'completed', 'paused', 'abandoned', name='conversationstatus')

    json_type = postgresql.JSONB(astext_type=sa.Text()) if is_postgres else sa.JSON()
    now_default = sa.text('CURRENT_TIMESTAMP')

    # Students table
    op.create_table(
        'students',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('hashed_password', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('is_verified', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.Column('last_login', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
    )
    op.create_index('ix_students_email', 'students', ['email'], unique=True)
    op.create_index('ix_students_email_active', 'students', ['email', 'is_active'])

    # Student profiles table
    op.create_table(
        'student_profiles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=False),
        sa.Column('is_complete', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('is_approved', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('completion_percentage', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('personal_info', json_type, nullable=False, server_default='{}'),
        sa.Column('academic_info', json_type, nullable=False, server_default='{}'),
        sa.Column('technical_skills', json_type, nullable=False, server_default='{}'),
        sa.Column('projects', json_type, nullable=False, server_default='[]'),
        sa.Column('experience', json_type, nullable=False, server_default='[]'),
        sa.Column('certifications', json_type, nullable=False, server_default='[]'),
        sa.Column('achievements', json_type, nullable=False, server_default='[]'),
        sa.Column('career_preferences', json_type, nullable=False, server_default='{}'),
        sa.Column('additional_info', json_type, nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.Column('approved_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['student_id'], ['students.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('student_id', name='uq_student_profile'),
    )
    op.create_index('ix_profiles_student_id', 'student_profiles', ['student_id'])
    op.create_index('ix_profiles_student_complete', 'student_profiles', ['student_id', 'is_complete'])

    # Profile sources table
    op.create_table(
        'profile_sources',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('profile_id', sa.Integer(), nullable=False),
        sa.Column('source_type', source_type, nullable=False),
        sa.Column('source_url', sa.String(length=500), nullable=True),
        sa.Column('source_file_name', sa.String(length=255), nullable=True),
        sa.Column('source_file_path', sa.String(length=500), nullable=True),
        sa.Column('extracted_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.Column('extraction_status', sa.String(length=50), nullable=False, server_default='pending'),
        sa.Column('extraction_error', sa.Text(), nullable=True),
        sa.Column('raw_data', json_type, nullable=False, server_default='{}'),
        sa.ForeignKeyConstraint(['profile_id'], ['student_profiles.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_sources_profile_type', 'profile_sources', ['profile_id', 'source_type'])

    # Profile fields table
    op.create_table(
        'profile_fields',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('profile_id', sa.Integer(), nullable=False),
        sa.Column('section', profile_section, nullable=False),
        sa.Column('field_name', sa.String(length=100), nullable=False),
        sa.Column('field_path', sa.String(length=200), nullable=False),
        sa.Column('value', sa.Text(), nullable=True),
        sa.Column('source_type', source_type, nullable=False),
        sa.Column('source_id', sa.Integer(), nullable=True),
        sa.Column('confidence', confidence_level, nullable=False, server_default='medium'),
        sa.Column('verification_status', verification_status, nullable=False, server_default='pending'),
        sa.Column('conflict_details', sa.Text(), nullable=True),
        sa.Column('student_confirmed', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('student_modified', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('student_value', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.Column('verified_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['profile_id'], ['student_profiles.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['source_id'], ['profile_sources.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('profile_id', 'section', 'field_name', 'source_type', name='uq_profile_field_source'),
    )
    op.create_index('ix_fields_profile_section', 'profile_fields', ['profile_id', 'section'])
    op.create_index('ix_fields_verification', 'profile_fields', ['profile_id', 'verification_status'])
    op.create_index('ix_fields_profile_field', 'profile_fields', ['profile_id', 'field_path'])

    # Conversation sessions table
    op.create_table(
        'conversation_sessions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=False),
        sa.Column('profile_id', sa.Integer(), nullable=False),
        sa.Column('status', conversation_status, nullable=False, server_default='active'),
        sa.Column('current_question_field', sa.String(length=200), nullable=True),
        sa.Column('questions_asked', json_type, nullable=False, server_default='[]'),
        sa.Column('missing_fields', json_type, nullable=False, server_default='[]'),
        sa.Column('turn_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('started_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('last_activity_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.ForeignKeyConstraint(['student_id'], ['students.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['profile_id'], ['student_profiles.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_sessions_student_status', 'conversation_sessions', ['student_id', 'status'])
    op.create_index('ix_sessions_profile', 'conversation_sessions', ['profile_id'])

    # Conversation messages table
    op.create_table(
        'conversation_messages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('session_id', sa.Integer(), nullable=False),
        sa.Column('role', message_role, nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('field_addressed', sa.String(length=200), nullable=True),
        sa.Column('is_skip', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('validation_error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=now_default),
        sa.ForeignKeyConstraint(['session_id'], ['conversation_sessions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_messages_session_created', 'conversation_messages', ['session_id', 'created_at'])


def downgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == 'postgresql'

    op.drop_table('conversation_messages')
    op.drop_table('conversation_sessions')
    op.drop_table('profile_fields')
    op.drop_table('profile_sources')
    op.drop_table('student_profiles')
    op.drop_table('students')

    if is_postgres:
        sa.Enum(name='messagerole').drop(bind, checkfirst=True)
        sa.Enum(name='conversationstatus').drop(bind, checkfirst=True)
        sa.Enum(name='profilesection').drop(bind, checkfirst=True)
        sa.Enum(name='confidencelevel').drop(bind, checkfirst=True)
        sa.Enum(name='verificationstatus').drop(bind, checkfirst=True)
        sa.Enum(name='sourcetype').drop(bind, checkfirst=True)
