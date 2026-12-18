"""Extract only Chromium's standard URL/port and chunked decoder paths from a pinned tree."""

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
DEST = Path(__file__).resolve().parents[1] / "NIHONIUM/net"


def source(path, digest):
    raw = (ROOT / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise SystemExit("unexpected Chromium revision for " + path)
    return raw.decode()


def extract(s, a, b):
    return s[s.index(a) : s.index(b, s.index(a) + 1)]


note = """// Chromium a21ce95c24ce3964416f09ae1862f53f319eb4d0. See docs/CHROMIUM-LICENSE.
// ALTOS modification, 2026-12-18: replace hosted dependencies with bounded views,
// omit logging and unused entry points. See tools/import_net.py and docs/MPL-1.1.txt.
"""
url = source(
    "url/third_party/mozilla/url_parse.cc",
    "c1a4ab27f34fac3c5b8c15441cbdbd55a5f7cef6ffff67d787851854b0318a6f",
)
shared = source(
    "url/url_parse_internal.h",
    "3bcebe23aa6c16ab8adbad9375f36f21b39a65b14682e2a28f7a2c997953c581",
)
s = note + url[: url.index("#include")] + shared[: shared.index("#ifndef")]
s += extract(shared, "namespace url {", "// Returns true if char is a slash.")
s += extract(url, "bool IsAuthorityTerminator(", "void ExtractFileName(")
s += extract(
    url,
    "Component MakeRange(size_t",
    "template <typename CHAR>\nvoid DoParseAfterNonSpecialScheme",
)
s += extract(
    url,
    "template <typename CHAR>\nint DoParsePort",
    "template <typename CHAR>\nvoid DoExtractFileName",
)
s += "}  // namespace\n"
s += extract(url, "int ParsePort(std::string_view", "int ParsePort(std::u16string_view")
s += extract(
    url,
    "Parsed ParseStandardUrl(std::string_view",
    "Parsed ParseStandardUrl(std::u16string_view",
)
s += "}  // namespace url\n"
s = (
    s.replace("std::pair<size_t, size_t>", "Offsets")
    .replace("std::basic_string_view", "View")
    .replace("std::string_view", "View<char>")
)
s = s.replace("std::min", "min_size").replace(
    "std::array<char, kMaxDigits + 1> digits;", "char digits[kMaxDigits + 1];"
)
s = s.replace("atoi(digits.data())", "decimal_port(digits)").replace(
    "CHECK_LE(begin, end);", "CHECK(begin <= end);"
)
s = s.replace(
    'DCHECK(auth.is_valid()) << "We should always get an authority";',
    "DCHECK(auth.is_valid());",
)
(DEST / "url_parse.inc").write_text(s)

h = source(
    "net/http/http_chunked_decoder.h",
    "ce598b30fc8f224f1e60f4be7e446a77efeebb80d2e69edbc70867e79e1add0e",
)
c = source(
    "net/http/http_chunked_decoder.cc",
    "662a5f12dca0dc66a3dd2d18698dab2074a1334f1f523047a4e647949d78996c",
)
s = (
    note
    + h[: h.index("#ifndef")]
    + h[h.index("namespace net {") : h.index("#endif")]
    + c
)
s = re.sub(r"^#include .*\n", "", s, flags=re.MULTILINE)
s = re.sub(r"^ +DVLOG\(1\) << .*;\n", "", s, flags=re.MULTILINE)
s = s.replace("NET_EXPORT_PRIVATE ", "").replace(
    "std::string line_buf_;", "LineBuffer line_buf_;"
)
s = s.replace("std::min", "min_size").replace("std::string_view", "View<const uint8_t>")
s = s.replace("base::saturated_cast<size_t>", "static_cast<size_t>").replace(
    "base::checked_cast", "static_cast"
)
s = s.replace(
    "std::ranges::all_of(chunk_size, base::IsHexDigit<char>)",
    "only_hex_digits(chunk_size)",
)
s = s.replace("base::HexStringToInt64", "hex_to_int64")
s = (
    s.replace("base::as_string_view(buf)", "buf")
    .replace("base::as_byte_span(line_buf_)", "line_buf_.view()")
    .replace("base::span", "View")
)
s = re.sub(r"\n{3,}", "\n\n", s)
(DEST / "http_chunked_decoder.inc").write_text(s)
