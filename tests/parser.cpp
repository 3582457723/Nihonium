#include "platform.h"
#include "blink/runtime.h"
#include "http.h"
#include "document.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>

int main() {
    char base[384] = "http://example.test/dir/file.html";
    for (const auto &e : blink::entity_table) {
        char name[64] = "&";
        memcpy(name + 1, blink::entity_names + e.entity_offset, e.length);
        unsigned n = e.length + 1;
        blink::SegmentedString src(name, n);
        src.pos = 1;
        bool wait = false;
        blink::DecodedHTMLEntity value;
        if (!blink::ConsumeHTMLEntity(src, value, wait) || wait || src.pos != n ||
            value.length != 1 + !!e.second_value ||
            value.data[0] != (e.first_value > 65535 ? 0xfffd : e.first_value) ||
            value.data[1] != e.second_value) {
            printf("Failure: %s\n", name);
            return 1;
        }
    }
    puts("All 2231 named HTML references matched.");
    char page[32769];
    const char *syntax = "<>&;\"=/'#?!-aLtRscript012\r\n \t";
    for (int i = 0; i < 4000; i++) {
        int n = rand() % 1500;
        for (int j = 0; j < n; j++)
            page[j] = (rand() % 8) ? syntax[rand() % strlen(syntax)] : rand() % 256;
        page[n] = 0;
        doc.reset(147);
        doc.parse(base, page, n, false);
        if (doc.used > doc.capacity || doc.lines > doc.limit)
            return 1;
    }
    puts("4000 mixed HTML input tests passed.");
    return 0;
}
