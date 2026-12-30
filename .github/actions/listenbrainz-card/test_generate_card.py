import unittest
from urllib.parse import urlsplit

import generate_card


class ListenBrainzCardTests(unittest.TestCase):
    def setUp(self):
        self.response = {
            "payload": {
                "listens": [
                    {
                        "listened_at": 1_700_000_000,
                        "track_metadata": {
                            "track_name": "Song <One>",
                            "artist_name": "Artist & Band",
                            "release_name": "Album \"A\"",
                        },
                    }
                ]
            }
        }

    def test_extracts_track_fields_from_listenbrainz_response(self):
        self.assertEqual(
            generate_card.first_track(self.response),
            {
                "title": "Song <One>",
                "artist": "Artist & Band",
                "album": 'Album "A"',
                "listened_at": 1_700_000_000,
            },
        )

    def test_empty_or_incomplete_response_has_no_track(self):
        self.assertIsNone(generate_card.first_track({"payload": {"listens": []}}))
        self.assertIsNone(generate_card.first_track({"payload": {"listens": [{"track_metadata": {"track_name": "Missing artist"}}]}}))
        self.assertIsNone(generate_card.first_track({}))

    def test_playing_card_escapes_remote_text(self):
        track = generate_card.first_track(self.response)
        svg = generate_card.render_svg(track, True)
        self.assertIn("NOW PLAYING", svg)
        self.assertIn("Song &lt;One&gt;", svg)
        self.assertIn("Artist &amp; Band", svg)
        self.assertIn("Album &quot;A&quot;", svg)
        self.assertNotIn("Song <One>", svg)

    def test_recent_card_includes_utc_timestamp(self):
        track = generate_card.first_track(self.response)
        svg = generate_card.render_svg(track, False)
        self.assertIn("LAST LISTEN · Nov 14, 2023 22:13 UTC", svg)

    def test_empty_card_has_helpful_placeholder(self):
        svg = generate_card.render_svg(None, False)
        self.assertIn("No public listens yet", svg)
        self.assertIn("Connect Aeri to ListenBrainz", svg)

    def test_long_fields_are_shortened(self):
        self.assertEqual(generate_card.shorten("a" * 50, 10), "a" * 9 + "…")
        self.assertEqual(generate_card.shorten("  short  title ", 20), "short title")

    def test_api_endpoint_encodes_username_and_keeps_api_prefix(self):
        url = generate_card.api_endpoint("https://example.test/apis/listenbrainz/1/", "a user", "listens?count=1")
        parsed = urlsplit(url)
        self.assertEqual(parsed.path, "/apis/listenbrainz/1/user/a%20user/listens")
        self.assertEqual(parsed.query, "count=1")

    def test_api_endpoint_rejects_unsafe_urls_and_usernames(self):
        with self.assertRaises(ValueError):
            generate_card.api_endpoint("file:///etc", "alice", "listens")
        with self.assertRaises(ValueError):
            generate_card.api_endpoint("https://example.test/1?token=x", "alice", "listens")
        with self.assertRaises(ValueError):
            generate_card.api_endpoint("https://example.test/1", "../alice", "listens")


if __name__ == "__main__":
    unittest.main()
