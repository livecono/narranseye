"""Shared test fixtures."""

import asyncio
import os
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.models.base import Base

# Use SQLite for tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///test.db"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()
    # Cleanup test DB file
    if os.path.exists("test.db"):
        os.remove("test.db")


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest.fixture
def mock_llm_pool():
    pool = AsyncMock()
    pool.chat = AsyncMock(return_value='{"findings": []}')
    pool.close = AsyncMock()
    return pool


@pytest.fixture
def sample_diff():
    return """\
diff --git a/src/ftl/mapping.cpp b/src/ftl/mapping.cpp
index abc1234..def5678 100644
--- a/src/ftl/mapping.cpp
+++ b/src/ftl/mapping.cpp
@@ -100,6 +100,10 @@ void FTLMapping::UpdateMapping(uint32_t lba, uint32_t pba) {
     mapping_table_[lba] = pba;
+    // Update reverse mapping
+    reverse_table_[pba] = lba;
+    dirty_count_++;
+    if (dirty_count_ > FLUSH_THRESHOLD) {
+        FlushToNand();
+    }
 }
diff --git a/src/gc/garbage_collector.cpp b/src/gc/garbage_collector.cpp
new file mode 100644
--- /dev/null
+++ b/src/gc/garbage_collector.cpp
@@ -0,0 +1,5 @@
+#include "garbage_collector.h"
+
+void GarbageCollector::Run() {
+    // TODO: implement
+}
"""


@pytest.fixture
def sample_pr_info():
    from app.models.review_context import PRInfo

    return PRInfo(
        project_key="PROJ",
        repo_slug="ssd-firmware",
        pr_id=42,
        title="Add reverse mapping and GC stub",
        description="Implements reverse mapping table update and GC placeholder",
        author="developer",
        source_branch="feature/reverse-mapping",
        target_branch="main",
    )
