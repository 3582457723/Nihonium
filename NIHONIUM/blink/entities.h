// Included in namespace blink after the generated named character table.
struct EntityName {
    const char *data;
    unsigned n;
    unsigned size() const { return n; }
    LChar operator[](unsigned i) const {
        CHECK(i < n);
        return data[i];
    }
};
inline LChar HTMLEntityTableEntry::LastCharacter() const {
    return entity_names[entity_offset + length - 1];
}

struct EntityRange {
    const HTMLEntityTableEntry *entries;
    unsigned n;
    bool empty() const { return !n; }
    const HTMLEntityTableEntry &front() const {
        CHECK(n);
        return *entries;
    }
    template <class Project> EntityRange matching(UChar c, Project value) const {
        // The table is sorted by spelling. Narrow the current prefix by
        // finding the two bounds of the next character.
        unsigned lo = 0, hi = n;
        while (lo < hi) {
            unsigned mid = (lo + hi) / 2;
            if (value(entries[mid]) < c)
                lo = mid + 1;
            else
                hi = mid;
        }
        unsigned begin = lo;
        hi = n;
        while (lo < hi) {
            unsigned mid = (lo + hi) / 2;
            if (value(entries[mid]) <= c)
                lo = mid + 1;
            else
                hi = mid;
        }
        return {entries + begin, lo - begin};
    }
};
struct HTMLEntityTable {
    static EntityRange AllEntries() {
        return {entity_table, sizeof(entity_table) / sizeof(*entity_table)};
    }
    static EntityName EntityString(const HTMLEntityTableEntry &e) {
        return {entity_names + e.entity_offset, e.length};
    }
    static EntityRange EntriesStartingWith(UChar c) {
        return AllEntries().matching(c, [](const auto &e) { return EntityString(e)[0]; });
    }
};

// Only ASCII characters are consumed speculatively. Rolling back a byte
// offset avoids copying arbitrary-length sequences of decimal digits.
struct ConsumedCharacterBuffer {
    unsigned bytes = 0;
    void push_back(UChar c) {
        CHECK(c < 128);
        ++bytes;
    }
    void clear() { bytes = 0; }
};
inline void UnconsumeCharacters(SegmentedString &s, const ConsumedCharacterBuffer &buf) {
    CHECK(s.pos >= buf.bytes);
    s.pos -= buf.bytes;
}
constexpr bool IsAsciiDigit(UChar c) { return '0' <= c && c <= '9'; }
constexpr bool IsAsciiHexDigit(UChar c) {
    return IsAsciiDigit(c) || ('a' <= (c | 32) && (c | 32) <= 'f');
}
constexpr unsigned ToAsciiHexValue(UChar c) {
    return IsAsciiDigit(c) ? c - '0' : (c | 32) - 'a' + 10;
}
