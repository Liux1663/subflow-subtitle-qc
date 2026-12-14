import unittest
from subflow_qc import analyze_qc, auto_fix_cues, export_ass, export_srt, export_vtt, parse_subtitles

SAMPLE_SRT = """1
00:00:00,000 --> 00:00:00,500
Hi!

2
00:00:01,500 --> 00:00:05,000
This single subtitle line intentionally exceeds forty-two chars.

3
00:00:05,500 --> 00:00:08,500
Clean line.
"""


class TestSubflowQC(unittest.TestCase):
    def test_parse_and_qc_detects_brief_and_long_line(self):
        cues = parse_subtitles(SAMPLE_SRT)
        self.assertEqual(len(cues), 3)
        report = analyze_qc(cues, lang="English")
        self.assertEqual(report["total_cues"], 3)
        self.assertEqual(report["cues_with_warnings"], 2)
        self.assertLess(report["qc_score"], 100)

    def test_auto_fix_improves_score(self):
        cues = parse_subtitles(SAMPLE_SRT)
        auto_fix_cues(cues, lang="English")
        report = analyze_qc(cues, lang="English")
        self.assertGreaterEqual(cues[0].end_sec - cues[0].start_sec, 0.99)
        self.assertIn("\n", cues[1].text)
        self.assertEqual(report["qc_score"], 100)

    def test_fast_cps_flagged(self):
        fast_srt = "1\n00:00:00,000 --> 00:00:01,200\nToo many words squeezed into barely one second of screen time.\n"
        cues = parse_subtitles(fast_srt)
        report = analyze_qc(cues, lang="English")
        self.assertEqual(report["cues_with_warnings"], 1)
        self.assertTrue(any("Fast reading speed" in w for w in cues[0].warnings))

    def test_exports_srt_vtt_ass(self):
        cues = parse_subtitles(SAMPLE_SRT)
        self.assertIn("00:00:01,500 --> 00:00:05,000", export_srt(cues))
        self.assertTrue(export_vtt(cues).startswith("WEBVTT"))
        ass = export_ass(cues, width=1080, height=1920)
        self.assertIn("PlayResX: 1080", ass)
        self.assertIn("PlayResY: 1920", ass)
        self.assertIn("Dialogue: 1,", ass)


if __name__ == "__main__":
    unittest.main()
