#!/usr/bin/env python3
"""Break copies of a dashboard on purpose and make sure that check.py sees it."""

import copy
import json
import unittest

import check
import export

FILES = sorted((check.ROOT / "dashboards").glob("*.json"))
GOOD = json.loads(FILES[0].read_text(encoding="utf-8"))
NAME = "tesla" + "mate"
ALL = {f.name: f.read_text(encoding="utf-8") for f in FILES}


def problems(dashboard):
    text = json.dumps(dashboard, ensure_ascii=False)
    files = ALL | {FILES[0].name: text}
    return check.check_dashboards(files) + check.check_text(text) + check.check_name(FILES[0].name, text)


class Check(unittest.TestCase):
    def broken(self, expected, change):
        dashboard = copy.deepcopy(GOOD)
        change(dashboard)
        found = problems(dashboard)
        self.assertTrue(any(expected in p for p in found), f"{expected!r} not in {found}")

    def text(self, expected, value):
        self.broken(expected, lambda d: d.update(description=value))

    def test_good(self):
        self.assertEqual(problems(GOOD), [])

    def test_json(self):
        self.assertTrue(check.check_dashboards({"a.json": "{"}))

    def test_duplicate_uid(self):
        self.broken("is also in", lambda d: d.update(uid=json.loads(FILES[1].read_text())["uid"]))

    def test_server_fields(self):
        self.broken("server field", lambda d: d.update(id=7))
        self.broken("server field", lambda d: d.update(version=7))

    def test_saved_value(self):
        self.broken("saved value", lambda d: d["templating"]["list"][1].update(current={"text": "x", "value": "1"}))

    def test_datasource(self):
        def change(d):
            next(p for p in check.panels(d) if p.get("targets"))["targets"][0]["datasource"] = {
                "type": "grafana-postgresql-datasource", "uid": "PC98BA2F" + "4D77E1A42"}
        self.broken("datasource", change)
        self.broken("datasource", lambda d: d["panels"][0].update(datasource="My database"))

    def test_snapshot(self):
        self.broken("saved query result", lambda d: d["panels"][0].update(snapshotData=[]))

    def test_links(self):
        self.text("unknown dashboard", "/d/abcdefgh/other")
        self.text("external address", "see https://grafana.example.com/x")

    def test_private_text(self):
        self.text("VIN", "5YJ3E1EA7KF" + "317000")
        self.text("coordinates", "48.1372, 11.5756")
        self.text("e-mail", "someone@" + "example.com")
        self.text("token", "glsa_" + "abc123")
        self.text("token", "ghp_" + "a" * 36)
        self.text("hexadecimal", "0123456789" * 4)
        self.text("IP address", "192.168." + "1.20")
        self.text("private host", "grafana.tail1234." + "ts.net")
        self.text("private host", "Umb" + "rel server")
        self.text("street address", "Via Roma 12")
        self.text("street address", "Museumstraße 3")

    def test_map_position(self):
        self.broken("fixed map position", lambda d: d["panels"][0].update(options={"view": {"lat": 48.1, "lon": 11.5}}))

    def test_protected_name(self):
        for value in (NAME, "Tesla" + "Mate", "Tesla" + " Mate", "tesla" + "-mate"):
            self.text("protected name", value)
        self.broken("protected name", lambda d: d.update(tags=[NAME + "-x"]))

    def test_readme(self):
        self.assertEqual(check.check_name("README.md", check.DISCLAIMER), [])
        self.assertTrue(check.check_name("README.md", ""))
        self.assertTrue(check.check_name("README.md", check.DISCLAIMER + " For Tesla" + "Mate"))

    def test_private_words(self):
        self.assertTrue(check.check_text("My car is Bluebird", ["bluebird"]))

    def test_export_cleans(self):
        dirty = copy.deepcopy(GOOD) | {"id": 3, "version": 9}
        dirty["templating"]["list"][1]["current"] = {"text": "Private car", "value": "1"}
        self.assertEqual(export.clean({"dashboard": dirty, "meta": {}}), GOOD)


if __name__ == "__main__":
    unittest.main()
