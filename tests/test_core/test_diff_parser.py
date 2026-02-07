"""Tests for diff parser."""

from app.core.diff_parser import DiffParser


class TestDiffParser:
    def test_parse_empty_diff(self):
        result = DiffParser.parse("")
        assert result == []

    def test_parse_single_file_modification(self, sample_diff):
        files = DiffParser.parse(sample_diff)
        assert len(files) == 2

        mapping_file = files[0]
        assert mapping_file.file_path == "src/ftl/mapping.cpp"
        assert mapping_file.language == "cpp"
        assert not mapping_file.is_new
        assert not mapping_file.is_deleted
        assert len(mapping_file.changed_lines) > 0

    def test_parse_new_file(self, sample_diff):
        files = DiffParser.parse(sample_diff)
        gc_file = files[1]
        assert gc_file.file_path == "src/gc/garbage_collector.cpp"
        assert gc_file.is_new

    def test_parse_deleted_file(self):
        diff = """\
diff --git a/src/old.cpp b/src/old.cpp
deleted file mode 100644
index abc1234..0000000
--- a/src/old.cpp
+++ /dev/null
@@ -1,3 +0,0 @@
-#include "old.h"
-
-void old() {}
"""
        files = DiffParser.parse(diff)
        assert len(files) == 1
        assert files[0].is_deleted

    def test_parse_renamed_file(self):
        diff = """\
diff --git a/src/old_name.cpp b/src/new_name.cpp
index abc1234..def5678 100644
--- a/src/old_name.cpp
+++ b/src/new_name.cpp
@@ -1,3 +1,3 @@
 #include "header.h"
-void old_func() {}
+void new_func() {}
"""
        files = DiffParser.parse(diff)
        assert len(files) == 1
        assert files[0].file_path == "src/new_name.cpp"
        assert files[0].old_path == "src/old_name.cpp"

    def test_changed_lines_tracking(self):
        diff = """\
diff --git a/src/test.cpp b/src/test.cpp
index abc1234..def5678 100644
--- a/src/test.cpp
+++ b/src/test.cpp
@@ -10,4 +10,6 @@ void test() {
     int a = 1;
+    int b = 2;
+    int c = 3;
     return;
 }
"""
        files = DiffParser.parse(diff)
        assert len(files) == 1
        assert 11 in files[0].changed_lines
        assert 12 in files[0].changed_lines

    def test_language_detection(self):
        diff = """\
diff --git a/src/test.py b/src/test.py
index abc..def 100644
--- a/src/test.py
+++ b/src/test.py
@@ -1,1 +1,1 @@
-old
+new
"""
        files = DiffParser.parse(diff)
        assert files[0].language == "python"

    def test_diff_text_preserved(self, sample_diff):
        files = DiffParser.parse(sample_diff)
        assert "mapping_table_[lba] = pba;" in files[0].diff_text
