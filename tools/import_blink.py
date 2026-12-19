"""Rebuild the freestanding Blink files from the pinned Chromium tree, offline."""

import csv
import hashlib
import re
import sys
from pathlib import Path

REVISION = "a21ce95c24ce3964416f09ae1862f53f319eb4d0"
SOURCE = Path(sys.argv[1]) / "third_party/blink/renderer/core/html/parser"
DEST = Path(__file__).resolve().parents[1] / "NIHONIUM/blink"
HASH = {
    "html_tokenizer.cc": "c11b039f2c330e9f460a84dc545b087e60854a5c75c0184a817bcec3f725f034",
    "html_tokenizer.h": "bbddfa3f3c53d2ce3359a5d2f030fdfbe0fbbef5d48c60f49a885d3c0be52e80",
    "markup_tokenizer_inlines.h": "e19d50840a55bf1d1eab56583b906cbc1c582958299e90fdbb8c66667a804683",
    "input_stream_preprocessor.h": "155970185233fc870945466b2d5b41b9074a485c8a97de415d29fdaecf1b4bda",
}
for name, expected in HASH.items():
    data = (SOURCE / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise SystemExit(f"{name} does not match Chromium {REVISION}")
    src = re.sub(r"^#include .*\n", "", data.decode(), flags=re.MULTILINE)
    src = re.sub(r"#if defined\(COMPILER_MSVC\).*?#endif", "", src, flags=re.DOTALL)
    src = src.replace(
        "raw_ptr<Tokenizer, UnprotectedInRelease | DanglingUntriaged>", "Tokenizer*"
    )
    src = src.replace(
        "std::array<uint16_t, 128> character_scan_flags_",
        "uint16_t character_scan_flags_[128]",
    )
    src = src.replace("std::optional<", "Optional<").replace(
        "std::nullopt", "NoState{}"
    )
    src = src.replace(
        "base::span(buffered_end_tag_name_) ==\n         base::span(appropriate_end_tag_name_)",
        "buffered_end_tag_name_ == appropriate_end_tag_name_",
    )
    src = src.replace("  String BufferedCharacters() const;", "")
    src = re.sub(
        r"String HTMLTokenizer::BufferedCharacters\(\) const \{.*?\n\}",
        "",
        src,
        flags=re.DOTALL,
    )
    src = re.sub(r"\n{3,}", "\n\n", src)
    header = f"// Chromium {REVISION} / {name}\n// ALTOS freestanding adaptation. Regenerate with tools/import_blink.py.\n"
    (DEST / name.replace(".cc", ".inc")).write_text(header + src)

# The freestanding target has no ICU, standard containers or WTF strings.
# Preserve Blink's reference scanner while using a compact table built here.


def checked(name, digest):
    data = (SOURCE / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit(f"{name} does not match Chromium {REVISION}")
    return data.decode()


csv_data = checked(
    "html_entity_names.csv",
    "cbe0e84e1991ef897e4acdac48e9856401b6465c1c30b88acf7cb6cf3fe4b305",
)
table = checked(
    "html_entity_table.h",
    "f7ebfb074149cd8012b543ddfad0d2023fdfe739cbec400f1a8035686edd432b",
)
decl = checked(
    "html_entity_search.h",
    "674bc3a7b32752006c20b9340871a65eeed3fd20d9748b21b06332a331d3ef6d",
)
search = checked(
    "html_entity_search.cc",
    "0fcf1de0e2456506e592905e03ef6c47ddc7d8bd6eaa86e86c556859443753d6",
)
parser = checked(
    "html_entity_parser.cc",
    "98ac4182231aca821e5ed27288015bfb200d80d0059533a5e284298ff685e014",
)
pairs = sorted(csv.reader(csv_data.splitlines()))
chars = ""
entries = []
for name, values in pairs:
    cp = [int(x.removeprefix("U+"), 16) for x in values.split()] + [0]
    entries.append(f"{{{cp[0]}, {cp[1]}, {len(chars)}, {len(name)}}},\n")
    chars += name
assert len(chars) < 65536
s = f"// Chromium {REVISION}. Adapted to ALTOS by tools/import_blink.py.\n"
s += (
    table[: table.index("#ifndef")]
    + table[
        table.index("struct HTMLEntityTableEntry") : table.index(
            "class HTMLEntityTable {"
        )
    ]
)
s += (
    "static constexpr char entity_names[] =\n"
    + "".join('"' + chars[i : i + 90] + '"\n' for i in range(0, len(chars), 90))
    + ";\n"
)
s += (
    "static constexpr HTMLEntityTableEntry entity_table[] = {\n"
    + "".join(entries)
    + "};\n"
)
s += '#include "entities.h"\n'
s += (
    decl[: decl.index("#ifndef")]
    + decl[decl.index("class HTMLEntitySearch {") : decl.index("}  // namespace blink")]
)
s = s.replace("  STACK_ALLOCATED();", "").replace(
    "base::span<const HTMLEntityTableEntry>", "EntityRange"
)
s += (
    search[: search.index("#include")]
    + search[
        search.index("HTMLEntitySearch::HTMLEntitySearch()") : search.index(
            "}  // namespace blink"
        )
    ]
)
s = s.replace("std::optional<UChar>", "int").replace("std::nullopt", "-1")
s = s.replace(
    "std::ranges::equal_range(range_, next_character, std::less{},\n                                      projector)",
    "range_.matching(next_character, projector)",
)
s += (
    parser[: parser.index("#include")]
    + parser[
        parser.index("namespace {") : parser.index(
            "std::optional<DecodedHTMLEntity> DecodeNamedEntity"
        )
    ]
)
s = s.replace("base::span<const LChar>", "EntityName")
s = s.replace(
    "std::array<UChar, 32> kWindowsLatin1ExtensionArray",
    "UChar kWindowsLatin1ExtensionArray[32]",
)
s = s[: s.index("typedef Vector<UChar, 64>")] + s[s.index("bool ConsumeNamedEntity(") :]
s = s.replace(
    "UChar additional_allowed_character) {", "UChar additional_allowed_character = 0) {"
)
s = s.replace("U_IS_BMP(c)", "c <= 0xFFFF").replace("UCHAR_MAX_VALUE", "0x10FFFF")
(DEST / "html_entities.inc").write_text(s.rstrip() + "\n")

# Blink's CSS hexadecimal color conversion is usable without the compositor.
color_path = Path(sys.argv[1]) / "third_party/blink/renderer/platform/graphics/color.cc"
raw = color_path.read_bytes()
if (
    hashlib.sha256(raw).hexdigest()
    != "bdd14bfbac4a746c7e1ca6cb531d1117001c46810e38c42b3895ad47f02f787e"
):
    raise SystemExit(f"color.cc does not match Chromium {REVISION}")
color = raw.decode()
hex_source = color[
    color.index("// originally moved here from the CSS parser") : color.index(
        "inline const NamedColor* FindNamedColor"
    )
]
(DEST / "hex_color.inc").write_text(
    f"// Chromium {REVISION} / color.cc. Adapted for ALTOS by tools/import_blink.py.\n"
    + color[: color.index("#include")]
    + hex_source.replace("base::span", "View").rstrip()
    + "\n"
)
