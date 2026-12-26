import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_profile as bp  # noqa: E402


def repo(name, language="Shell", stars=1, fork=False, private=False):
    return dict(name=name, language=language, stargazers_count=stars, fork=fork, private=private)


FEATURED = [repo(name) for name in bp.PROJECTS]


class ProfileTest(unittest.TestCase):
    def test_forks_private_and_profile_repo_are_ignored(self):
        data = bp.summarize(FEATURED + [repo("f", fork=True), repo("p", private=True), repo(bp.USER)])
        self.assertEqual((data["repos"], data["stars"]), (len(bp.PROJECTS), len(bp.PROJECTS)))

    def test_missing_featured_repo_stops_the_build(self):
        with self.assertRaises(SystemExit):
            bp.summarize(FEATURED[1:])

    def test_cards_are_valid_and_self_contained(self):
        for name, content in bp.render(bp.summarize(FEATURED + [repo("x", "SCSS")])).items():
            with self.subTest(name):
                ET.fromstring(content)
                self.assertNotRegex(content.replace("http://www.w3.org/2000/svg", ""), r"https?://|<script|href=")

    def test_readme_images_exist(self):
        rendered = bp.render(bp.summarize(FEATURED))
        used = set(re.findall(r'assets/([\w-]+\.svg)', (ROOT / "README.md").read_text(encoding="utf-8")))
        self.assertEqual(used, set(rendered))


if __name__ == "__main__":
    unittest.main()
