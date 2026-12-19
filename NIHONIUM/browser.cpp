#include "platform.h"
#include "blink/runtime.h"
#include "http.h"
#include "document.h"
#include "display.h"

namespace {
constexpr char home[] = "nihonium://home";
constexpr char guide[] = "nihonium://guide";
constexpr char about[] = "nihonium://about";
constexpr char guide_doc[] =
    "<h1>使い方</h1>"
#ifdef NH_TLS
    "<p>https:// または http:// で始まる URL を入力し、Enter で開きます。</p>"
#else
    "<p>アドレス欄に http:// で始まる URL を入力し、Enter で開きます。</p>"
#endif
    "<p>HTTP は暗号化されません。個人情報を入力しないでください。</p>"
    "<h2>キーボード</h2>"
    "<p>Ctrl+L または / でアドレスを入力</p><p>N でリンクを選択、Enter で移動</p>"
    "<p>左右で戻る・進む。上下でスクロール。</p>"
    "<p>H でホーム、R で再読込、Esc で入力を中止、Q で終了。</p>"
    "<p><a href='nihonium://about'>このブラウザについて</a></p>"
    "<p><a href='nihonium://home'>ホームへ戻る</a></p>";
constexpr char about_doc[] =
    "<h1>Nihonium Browser / ALTOS</h1>"
    "<p>Chromium 156 の部分移植版</p>"
    "<h2>移植した機能</h2><p>Blink HTMLTokenizer、URL 解析、HTTP チャンクの処理。</p>"
    "<p>ALTOS の DNS と TCP で直接接続します。</p>"
#ifdef NH_TLS
    "<p>HTTPS は ALTOS の TLS 1.2 で証明書を検証します。</p>"
#else
    "<p>このビルドは HTTP のみに対応しています。</p>"
#endif
    "<h2>制限</h2><p>文字色は一部対応。CSS レイアウト、JavaScript と画像は未対応です。</p>"
    "<p>フォント  美咲ゴシック / Num Kadoma</p>"
    "<p><a href='nihonium://guide'>使い方</a>  <a href='nihonium://home'>ホーム</a></p>";

char history[12][URL_SIZE], address[URL_SIZE], input[URL_SIZE];
int current = -1, last = -1;
bool editing, select_all, quit, pressed;
const char *message = nullptr;
bool identical(const char *a, const char *b) {
    while (*a && *a == *b) {
        ++a;
        ++b;
    }
    return *a == *b;
}
bool is_home() { return same(address, home) && !message; }
int field_left() { return width > 250 * z ? 72 * z : 52 * z; }
int field_right() { return width - 37 * z; }
int home_field() { return toolbar + (height - toolbar - footer) * 35 / 100; }
int home_links() { return home_field() + 23 * z; }

// 9 x 9 bitmaps stay legible at every integer scale including the game canvas.
enum Icon { Back, Forward, Home, Reload, Close };
void icon(int x, int y, Icon id, uint32_t color) {
    static constexpr uint16_t bits[][9] = {{0, 32, 64, 128, 511, 128, 64, 32, 0},
                                           {0, 8, 4, 2, 511, 2, 4, 8, 0},
                                           {16, 40, 68, 130, 325, 68, 84, 84, 124},
                                           {56, 68, 130, 256, 271, 129, 66, 60, 0},
                                           {0, 130, 68, 40, 16, 40, 68, 130, 0}};
    for (int row = 0; row < 9; row++)
        for (int col = 0; col < 9; col++)
            if (bits[id][row] & (256 >> col))
                box(x + col * z, y + row * z, z, z, color);
}

void draw_entry(int left, int y, int right) {
    const char *p = input;
    int max = (right - left - 9 * z) / (5 * z);
    if (int(len(p)) > max)
        p += len(p) - max;
    if (select_all)
        box(left + 3 * z, y - z, int(len(p)) * 5 * z, 9 * z, 0xc9dafa);
    else
        box(left + 4 * z + int(len(p)) * 5 * z, y, z, 8 * z, accent);
    box(left, y + 10 * z, right - left, z, accent);
    label(left + 4 * z, y, p, z, ink, right - 2 * z);
}
void draw_bar() {
    box(0, 0, width, toolbar, soft);
    int y = (toolbar - 8 * z) / 2;
    icon(3 * z, y, Back, current > 0 ? ink : 0xa2adbf);
    icon(17 * z, y, Forward, current < last ? ink : 0xa2adbf);
    icon(32 * z, y, Home, ink);
    if (field_left() > 52 * z)
        icon(50 * z, y, Reload, ink);
    int x = field_left(), right = field_right();
    box(x, y - 4 * z, right - x, 15 * z, white);
    if (editing)
        draw_entry(x, y, right);
    else {
        const char *p = address;
        if (width < 250 * z) {
            if (is_home())
                p = "ホーム";
            else if (same(address, guide))
                p = "使い方";
            else if (same(address, about))
                p = "移植状況";
            else if (prefix(address, "https://"))
                p += 8;
            else if (prefix(address, "http://"))
                p += 7;
        }
        label(x + 4 * z, y, p, z, ink, right - 2 * z);
    }
    box(right, y - 4 * z, 16 * z, 15 * z, accent);
    icon(right + 3 * z, y - 1 * z, Forward, white);
    icon(width - 15 * z, y, Close, ink);
}
void draw_content() {
    if (is_home()) {
        landscape();
        int size = z * 2;
        int x = (width - 53 * size) / 2;
        int top = toolbar + (height - toolbar - footer) / 8;
        logo(x, top, size);
        label(x + 13 * size, top + size, "Nihonium", size, ink);
        int y = home_field();
        int half = smaller(width * 39 / 100, 121 * z), left = width / 2 - half;
        box(left, y, 2 * half, 16 * z, white);
        if (editing)
            draw_entry(left, y + 4 * z, left + 2 * half - 16 * z);
        else
            label(left + 5 * z, y + 5 * z, "URL を入力", z, muted, left + 2 * half - 18 * z);
        box(left + 2 * half - 16 * z, y, 16 * z, 16 * z, accent);
        icon(left + 2 * half - 13 * z, y + 3 * z, Forward, white);
        y = home_links();
        box(width / 2 - 54 * z, y - 3 * z, 47 * z, 14 * z, 0xfff5e8);
        box(width / 2 + 7 * z, y - 3 * z, 47 * z, 14 * z, 0xfff5e8);
        label(width / 2 - 43 * z, y, "使い方", z, ink);
        label(width / 2 + 13 * z, y, "移植状況", z, ink);
    } else if (message) {
        label(7 * z, toolbar + 10 * z, "Nihonium", z, accent);
        label(7 * z, toolbar + 26 * z, message, z, ink, width - 4 * z);
        label(7 * z, toolbar + 44 * z, "H  ホーム   /  URL", z, muted);
    } else {
        int leading = 12 * z;
        for (int row = 0; row < rows && row + doc.scroll < doc.lines; row++) {
            int y = toolbar + 6 * z + row * leading;
            if (y >= band + height_band || y + 10 * z < band)
                continue;
            int line = row + doc.scroll, x = 6 * z;
            for (int i = doc.start[line]; i < doc.start[line + 1]; ++i) {
                auto c = doc.cells[i];
                int a = advance(c.ch) * z;
                if (c.link && c.link == doc.selected)
                    box(x, y - z, a, 11 * z, 0xd8e8ff);
                glyph(x, y, c.ch, z, c.link ? 0x1948ab : doc.colors.rgb[c.style]);
                if (c.link)
                    box(x, y + 8 * z, a, z, 0x3666ba);
                x += a;
            }
        }
        if (doc.lines > rows) {
            int track = height - footer - toolbar;
            int thumb = larger(3 * z, track * rows / doc.lines);
            box(width - 3 * z, toolbar + doc.scroll * (track - thumb) / (doc.lines - rows), 2 * z,
                thumb, muted);
        }
    }
    box(0, height - footer, width, footer, ink);
    const char *status = editing                       ? "Enter  開く    Esc  取消"
                         : is_home()                   ? "ALTOS  /  Nihonium Browser"
                         : message                     ? "ALTOS"
                         : doc.clipped                 ? "表示上限に達しました"
                         : doc.selected                ? doc.href[doc.selected - 1]
                         : prefix(address, "https://") ? "HTTPS  /  TLS 1.2"
                         : prefix(address, "http://")  ? "HTTP  暗号化なし"
                                                       : "ALTOS  /  ローカル";
    label(4 * z, height - footer + 3 * z, status, z, white, width - 2 * z);
}

void draw() {
    workspace.canvas[0] = 0;
    for (band = 0; band < height; band += 4) {
        height_band = smaller(4, height - band);
        strip = workspace.canvas + (use_frame ? band * width : 0);
        box(0, band, width, height_band, white);
        if (band < toolbar)
            draw_bar();
        if (band + height_band > toolbar)
            draw_content();
        if (blit(0, band, width, height_band, strip) < 0) {
            quit = true;
            return;
        }
    }
    if (present(workspace.canvas) < 0)
        quit = true;
}
void visit(const char *requested, bool remember = true) {
    if (!*requested)
        return;
    if (!copy(address, requested))
        return;
    editing = false;
    message = nullptr;
    doc.reset(width / z - 13);
    if (same(address, guide))
        doc.parse(address, guide_doc, sizeof(guide_doc) - 1, false);
    else if (same(address, about))
        doc.parse(address, about_doc, sizeof(about_doc) - 1, false);
    else if (!same(address, home)) {
        message = "読み込み中...";
        draw();
        for (int hops = 0; hops <= 4; ++hops) {
            message = request(address);
            if (message)
                break;
            if (source.status >= 300 && source.status < 400) {
                char next[URL_SIZE];
                if (hops == 4 || !resolve_link(address, source.location, next)) {
                    message = "転送先を開けません";
                    break;
                }
                if (prefix(address, "https://") && prefix(next, "http://")) {
                    message = "HTTP への転送を拒否しました";
                    break;
                }
                copy(address, next);
                continue;
            }
            doc.parse(address, workspace.input.wire, source.length, source.plain);
            break;
        }
    }
    if (remember && (current < 0 || !identical(history[current], address))) {
        if (current == 11) {
            for (int i = 0; i < 11; ++i)
                copy(history[i], history[i + 1]);
            --current;
        }
        last = ++current;
    }
    copy(history[current], address);
}
void back() {
    if (current > 0)
        visit(history[--current], false);
}
void forward() {
    if (current < last)
        visit(history[++current], false);
}
void begin(bool clear) {
    editing = true;
    select_all = !clear;
    if (clear)
        input[0] = 0;
    else
        copy(input, address);
}
void scroll(int n) { doc.scroll = larger(0, smaller(doc.lines - rows, doc.scroll + n)); }
void follow(int id) {
    if (id > 0 && id <= doc.links)
        visit(doc.href[id - 1]);
}
void click(int x, int y) {
    if (x < 0 || y < 0 || x >= width || y >= height)
        return;
    if (y < toolbar) {
        if (x < 14 * z)
            back();
        else if (x < 28 * z)
            forward();
        else if (x < 46 * z)
            visit(home);
        else if (x < field_left())
            visit(address, false);
        else if (x < field_right())
            begin(false);
        else if (x < width - 18 * z) {
            if (editing)
                visit(input);
            else
                visit(address, false);
        } else
            quit = true;
        return;
    }
    int half = smaller(width * 39 / 100, 121 * z);
    if (is_home() && y >= home_field() && y < home_field() + 16 * z &&
        magnitude(x - width / 2) <= half) {
        if (!editing)
            begin(true);
        else if (x >= width / 2 + half - 16 * z && *input)
            visit(input);
        return;
    }
    editing = false;
    if (is_home()) {
        if (y >= home_links() - 3 * z && y < home_links() + 11 * z &&
            magnitude(x - width / 2) <= 54 * z && magnitude(x - width / 2) >= 7 * z)
            visit(x < width / 2 ? guide : about);
    } else if (!message && y >= toolbar + 6 * z && y < height - footer && x >= 6 * z) {
        int row = (y - toolbar - 6 * z) / (12 * z);
        if (row < rows)
            follow(doc.link_at(doc.scroll + row, x / z - 6));
    }
}
void key(int k) {
    if (k == 12) {
        begin(false);
        return;
    }
    if (editing) {
        auto n = len(input);
        if (k == 27)
            editing = false;
        else if (k == 1)
            select_all = true;
        else if (k == 13 || k == 10) {
            if (n)
                visit(input);
            else
                editing = false;
        } else if (k == 8 || k == 127) {
            if (n)
                input[select_all ? 0 : n - 1] = 0;
            select_all = false;
        } else if (k >= 33 && k <= 126) {
            if (select_all) {
                n = 0;
                select_all = false;
            }
            if (n + 1 < sizeof(input)) {
                input[n] = char(k);
                input[n + 1] = 0;
            }
        }
        return;
    }
    switch (k) {
    case 'Q':
    case 'q':
    case 27:
        quit = true;
        break;
    case 'h':
        if (is_home()) {
            begin(true);
            key(k);
        } else
            visit(home);
        break;
    case 'H':
        visit(home);
        break;
    case 'R':
    case 'r':
    case 18:
        visit(address, false);
        break;
    case '/':
        begin(true);
        break;
    case 8:
    case 0x103:
        back();
        break;
    case 0x104:
        forward();
        break;
    case 0x101:
    case 'k':
        scroll(-1);
        break;
    case 0x102:
    case 'j':
        scroll(1);
        break;
    case ' ':
        scroll(larger(1, rows - 1));
        break;
    case 'N':
    case 'n':
    case 9:
        doc.select_next(rows);
        scroll(0);
        break;
    case 10:
    case 13:
        if (doc.selected)
            follow(doc.selected);
        else
            begin(true);
        break;
    case '?':
        visit(guide);
        break;
    default:
        if (is_home() && k >= 33 && k < 127) {
            begin(true);
            key(k);
        }
    }
}
} // namespace
int browser_main(int w, int h, int game) {
    use_frame = game;
    width = w;
    height = h;
    z = smaller(3, smaller(w / 300, h / 204));
    if (z < 1)
        z = 1;
    toolbar = 23 * z;
    footer = 14 * z;
    rows = larger(1, (height - toolbar - footer - 9 * z) / (12 * z));
    visit(home);
    bool dirty = true;
    while (!quit) {
        if (dirty) {
            draw();
            dirty = false;
            continue;
        }
        for (int n = 0; n < 24 && !quit; n++) {
            NhEvent ev;
            int r = poll_input(&ev);
            if (r < 0)
                return 1;
            if (!r)
                break;
            if (ev.type == 1) {
                key(ev.value);
                dirty = true;
            }
            if (ev.type == 2) {
                if ((ev.buttons & 1) && !pressed) {
                    click(ev.x, ev.y);
                    dirty = true;
                }
                pressed = ev.buttons & 1;
            }
            if (ev.type == 3) {
                scroll(-3 * larger(-30, smaller(30, ev.value)));
                dirty = true;
            }
        }
        if (!dirty && idle() < 0)
            return 1;
    }
    return 0;
}
