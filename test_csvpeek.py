import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import csvpeek


class CsvPeekTests(unittest.TestCase):
    def test_infers_types_and_missing_values(self):
        data = (
            "id,price,active,joined,note\n"
            "1,9.5,true,2025-01-02,first\n"
            "2,,false,2025-02-03,first\n"
            "3,12.5,true,2025-03-04,second\n"
        )

        profile = csvpeek.profile_csv(data, source="sample.csv")
        kinds = {column.name: column.kind for column in profile.columns}

        self.assertEqual(3, profile.rows)
        self.assertEqual("integer", kinds["id"])
        self.assertEqual("float", kinds["price"])
        self.assertEqual("boolean", kinds["active"])
        self.assertEqual("date", kinds["joined"])
        self.assertEqual("text", kinds["note"])
        price = profile.columns[1]
        self.assertEqual(1, price.empty)
        self.assertEqual(2, price.non_empty)
        self.assertEqual(2, price.unique)

    def test_sniffs_semicolon_delimiter(self):
        data = "name;score\nAda;98\nLin;95\n"

        profile = csvpeek.profile_csv(data, source="scores.csv")

        self.assertEqual(";", profile.delimiter)
        self.assertEqual(["name", "score"], [column.name for column in profile.columns])

    def test_normalizes_headers_and_ragged_rows(self):
        data = ",value,value\n1,a,x,extra\n2,b\n"

        profile = csvpeek.profile_csv(data, source="ragged.csv")

        self.assertEqual(
            ["column_1", "value", "value_2"],
            [column.name for column in profile.columns],
        )
        self.assertEqual(2, profile.ragged_rows)

    def test_json_command(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "sample.csv"
            path.write_text("name,count\nAda,2\nLin,3\n", encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(Path(csvpeek.__file__).resolve()),
                    "--json",
                    str(path),
                ],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(2, payload["rows"])
            self.assertEqual("integer", payload["columns"][1]["kind"])

    def test_empty_input_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            csvpeek.profile_csv("", source="<stdin>")
        self.assertEqual("", io.StringIO("").read())


if __name__ == "__main__":
    unittest.main()
