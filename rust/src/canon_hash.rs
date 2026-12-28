#![forbid(unsafe_code)]

use std::fmt::Write as _;

/// Minimal dependency-free JSON AST preserving exact integer vs decimal/float distinction.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum JsonVal {
    Null,
    Bool(bool),
    Int(i128),
    NumStr(String),
    Str(String),
    Arr(Vec<JsonVal>),
    Obj(Vec<(String, JsonVal)>),
}

impl JsonVal {
    pub fn as_str(&self) -> Option<&str> {
        match self {
            Self::Str(s) => Some(s.as_str()),
            _ => None,
        }
    }

    pub fn as_i128(&self) -> Option<i128> {
        match self {
            Self::Int(v) => Some(*v),
            _ => None,
        }
    }

    pub fn as_arr(&self) -> Option<&[JsonVal]> {
        match self {
            Self::Arr(a) => Some(a.as_slice()),
            _ => None,
        }
    }

    pub fn get(&self, key: &str) -> Option<&JsonVal> {
        match self {
            Self::Obj(entries) => entries.iter().find(|(k, _)| k == key).map(|(_, v)| v),
            _ => None,
        }
    }
}

struct Parser<'a> {
    bytes: &'a [u8],
    pos: usize,
}

impl<'a> Parser<'a> {
    fn new(input: &'a str) -> Self {
        Self {
            bytes: input.as_bytes(),
            pos: 0,
        }
    }

    fn skip_ws(&mut self) {
        while self.pos < self.bytes.len() && self.bytes[self.pos].is_ascii_whitespace() {
            self.pos += 1;
        }
    }

    fn peek(&self) -> Option<u8> {
        self.bytes.get(self.pos).copied()
    }

    fn next(&mut self) -> Option<u8> {
        let b = self.peek()?;
        self.pos += 1;
        Some(b)
    }

    fn expect(&mut self, expected: &[u8]) -> Result<(), String> {
        for &b in expected {
            if self.next() != Some(b) {
                return Err(format!("unexpected token at byte {}", self.pos));
            }
        }
        Ok(())
    }

    fn parse_val(&mut self) -> Result<JsonVal, String> {
        self.skip_ws();
        match self.peek() {
            Some(b'n') => {
                self.expect(b"null")?;
                Ok(JsonVal::Null)
            }
            Some(b't') => {
                self.expect(b"true")?;
                Ok(JsonVal::Bool(true))
            }
            Some(b'f') => {
                self.expect(b"false")?;
                Ok(JsonVal::Bool(false))
            }
            Some(b'"') => self.parse_string().map(JsonVal::Str),
            Some(b'[') => self.parse_array(),
            Some(b'{') => self.parse_object(),
            Some(b'-' | b'0'..=b'9') => self.parse_number(),
            _ => Err(format!("invalid JSON value at byte {}", self.pos)),
        }
    }

    fn parse_string(&mut self) -> Result<String, String> {
        self.expect(b"\"")?;
        let mut out = String::new();
        while let Some(b) = self.next() {
            if b == b'"' {
                return Ok(out);
            }
            if b == b'\\' {
                self.parse_escape(&mut out)?;
                continue;
            }
            if b < 0x80 {
                out.push(b as char);
            } else {
                let start = self.pos - 1;
                let width = utf8_width(b)?;
                let end = start + width;
                if end > self.bytes.len() {
                    return Err("truncated utf-8 sequence".to_string());
                }
                let s = std::str::from_utf8(&self.bytes[start..end])
                    .map_err(|_| "invalid utf-8".to_string())?;
                out.push_str(s);
                self.pos = end;
            }
        }
        Err("unterminated string".to_string())
    }

    fn parse_escape(&mut self, out: &mut String) -> Result<(), String> {
        match self.next() {
            Some(b'"') => out.push('"'),
            Some(b'\\') => out.push('\\'),
            Some(b'/') => out.push('/'),
            Some(b'b') => out.push('\x08'),
            Some(b'f') => out.push('\x0c'),
            Some(b'n') => out.push('\n'),
            Some(b'r') => out.push('\r'),
            Some(b't') => out.push('\t'),
            Some(b'u') => {
                let cp = self.parse_hex4()?;
                let ch = self.resolve_unicode(cp)?;
                out.push(ch);
            }
            _ => return Err("invalid escape sequence".to_string()),
        }
        Ok(())
    }

    fn parse_hex4(&mut self) -> Result<u16, String> {
        if self.pos + 4 > self.bytes.len() {
            return Err("truncated unicode escape".to_string());
        }
        let s = std::str::from_utf8(&self.bytes[self.pos..self.pos + 4])
            .map_err(|_| "invalid hex escape".to_string())?;
        self.pos += 4;
        u16::from_str_radix(s, 16).map_err(|_| "invalid hex digits".to_string())
    }

    fn resolve_unicode(&mut self, cp: u16) -> Result<char, String> {
        if (0xD800..=0xDBFF).contains(&cp) {
            self.expect(b"\\u")?;
            let low = self.parse_hex4()?;
            if !(0xDC00..=0xDFFF).contains(&low) {
                return Err("invalid surrogate pair".to_string());
            }
            let combined = 0x10000 + (((u32::from(cp) - 0xD800) << 10) | (u32::from(low) - 0xDC00));
            char::from_u32(combined).ok_or_else(|| "invalid codepoint".to_string())
        } else {
            char::from_u32(u32::from(cp)).ok_or_else(|| "invalid codepoint".to_string())
        }
    }

    fn parse_number(&mut self) -> Result<JsonVal, String> {
        let start = self.pos;
        let mut is_float = false;
        while let Some(b) = self.peek() {
            match b {
                b'0'..=b'9' | b'-' | b'+' => self.pos += 1,
                b'.' | b'e' | b'E' => {
                    is_float = true;
                    self.pos += 1;
                }
                _ => break,
            }
        }
        let raw = std::str::from_utf8(&self.bytes[start..self.pos])
            .map_err(|_| "invalid number".to_string())?;
        if !is_float {
            if let Ok(v) = raw.parse::<i128>() {
                return Ok(JsonVal::Int(v));
            }
        }
        Ok(JsonVal::NumStr(raw.to_string()))
    }

    fn parse_array(&mut self) -> Result<JsonVal, String> {
        self.expect(b"[")?;
        let mut items = Vec::new();
        self.skip_ws();
        if self.peek() == Some(b']') {
            self.pos += 1;
            return Ok(JsonVal::Arr(items));
        }
        loop {
            items.push(self.parse_val()?);
            self.skip_ws();
            match self.next() {
                Some(b',') => continue,
                Some(b']') => return Ok(JsonVal::Arr(items)),
                _ => return Err("expected ',' or ']' in array".to_string()),
            }
        }
    }

    fn parse_object(&mut self) -> Result<JsonVal, String> {
        self.expect(b"{")?;
        let mut entries = Vec::new();
        self.skip_ws();
        if self.peek() == Some(b'}') {
            self.pos += 1;
            return Ok(JsonVal::Obj(entries));
        }
        loop {
            self.skip_ws();
            let key = self.parse_string()?;
            self.skip_ws();
            self.expect(b":")?;
            let val = self.parse_val()?;
            entries.push((key, val));
            self.skip_ws();
            match self.next() {
                Some(b',') => continue,
                Some(b'}') => return Ok(JsonVal::Obj(entries)),
                _ => return Err("expected ',' or '}' in object".to_string()),
            }
        }
    }
}

fn utf8_width(first: u8) -> Result<usize, String> {
    if first & 0b1110_0000 == 0b1100_0000 {
        Ok(2)
    } else if first & 0b1111_0000 == 0b1110_0000 {
        Ok(3)
    } else if first & 0b1111_1000 == 0b1111_0000 {
        Ok(4)
    } else {
        Err("invalid utf-8 lead byte".to_string())
    }
}

pub fn parse_json(input: &str) -> Result<JsonVal, String> {
    let mut parser = Parser::new(input);
    let val = parser.parse_val()?;
    parser.skip_ws();
    if parser.pos != parser.bytes.len() {
        return Err("trailing characters after JSON".to_string());
    }
    Ok(val)
}

/// Typed canonical serializer matching Python `canonical_encode` 1:1.
pub fn canonical_encode(val: &JsonVal, out: &mut Vec<u8>) {
    match val {
        JsonVal::Null => out.extend_from_slice(b"N"),
        JsonVal::Bool(true) => out.extend_from_slice(b"B:1"),
        JsonVal::Bool(false) => out.extend_from_slice(b"B:0"),
        JsonVal::Int(v) => {
            out.extend_from_slice(b"I:");
            out.extend_from_slice(v.to_string().as_bytes());
        }
        JsonVal::NumStr(s) => {
            out.extend_from_slice(b"F:");
            out.extend_from_slice(s.as_bytes());
        }
        JsonVal::Str(s) => {
            out.extend_from_slice(b"S:");
            out.extend_from_slice(s.len().to_string().as_bytes());
            out.push(b':');
            out.extend_from_slice(s.as_bytes());
        }
        JsonVal::Arr(items) => {
            out.extend_from_slice(b"L:[");
            for (idx, item) in items.iter().enumerate() {
                if idx > 0 {
                    out.push(b',');
                }
                canonical_encode(item, out);
            }
            out.push(b']');
        }
        JsonVal::Obj(entries) => {
            if entries.len() == 1 && entries[0].0 == "__decimal__" {
                if let JsonVal::Str(dec) = &entries[0].1 {
                    out.extend_from_slice(b"D:");
                    out.extend_from_slice(dec.as_bytes());
                    return;
                }
            }
            let mut sorted: Vec<&(String, JsonVal)> = entries.iter().collect();
            sorted.sort_by(|a, b| a.0.as_bytes().cmp(b.0.as_bytes()));
            out.extend_from_slice(b"M:{");
            for (idx, (k, v)) in sorted.iter().enumerate() {
                if idx > 0 {
                    out.push(b',');
                }
                out.extend_from_slice(b"S:");
                out.extend_from_slice(k.len().to_string().as_bytes());
                out.push(b':');
                out.extend_from_slice(k.as_bytes());
                out.push(b'=');
                canonical_encode(v, out);
            }
            out.push(b'}');
        }
    }
}

const K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

/// FIPS 180-4 SHA-256 hex digest without external crates.
pub fn sha256_hex(data: &[u8]) -> String {
    let mut state: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab,
        0x5be0cd19,
    ];
    let mut padded = data.to_vec();
    let bit_len = (data.len() as u64).wrapping_mul(8);
    padded.push(0x80);
    while padded.len() % 64 != 56 {
        padded.push(0);
    }
    padded.extend_from_slice(&bit_len.to_be_bytes());
    for chunk in padded.as_chunks::<64>().0 {
        compress_block(&mut state, chunk);
    }
    let mut hex = String::with_capacity(64);
    for word in state {
        let _ = write!(hex, "{word:08x}");
    }
    hex
}

fn compress_block(state: &mut [u32; 8], block: &[u8]) {
    let mut w = [0u32; 64];
    for (idx, word) in w.iter_mut().take(16).enumerate() {
        let off = idx * 4;
        *word = u32::from_be_bytes([block[off], block[off + 1], block[off + 2], block[off + 3]]);
    }
    for idx in 16..64 {
        let s0 = w[idx - 15].rotate_right(7) ^ w[idx - 15].rotate_right(18) ^ (w[idx - 15] >> 3);
        let s1 = w[idx - 2].rotate_right(17) ^ w[idx - 2].rotate_right(19) ^ (w[idx - 2] >> 10);
        w[idx] = w[idx - 16]
            .wrapping_add(s0)
            .wrapping_add(w[idx - 7])
            .wrapping_add(s1);
    }
    let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut h] = *state;
    for idx in 0..64 {
        let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
        let ch = (e & f) ^ ((!e) & g);
        let temp1 = h
            .wrapping_add(s1)
            .wrapping_add(ch)
            .wrapping_add(K[idx])
            .wrapping_add(w[idx]);
        let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
        let maj = (a & b) ^ (a & c) ^ (b & c);
        let temp2 = s0.wrapping_add(maj);
        h = g;
        g = f;
        f = e;
        e = d.wrapping_add(temp1);
        d = c;
        c = b;
        b = a;
        a = temp1.wrapping_add(temp2);
    }
    let deltas = [a, b, c, d, e, f, g, h];
    for (slot, delta) in state.iter_mut().zip(deltas) {
        *slot = slot.wrapping_add(delta);
    }
}

pub fn canonical_row_sha256(val: &JsonVal) -> String {
    let mut buf = Vec::new();
    canonical_encode(val, &mut buf);
    sha256_hex(&buf)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_sha256_fips_vectors() {
        assert_eq!(
            sha256_hex(b""),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        assert_eq!(
            sha256_hex(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }

    #[test]
    fn test_canonical_distinguishes_types() {
        let int_v = parse_json("{\"a\": 1}").unwrap();
        let str_v = parse_json("{\"a\": \"1\"}").unwrap();
        let dec_v = parse_json("{\"a\": {\"__decimal__\": \"1.0\"}}").unwrap();
        let null_v = parse_json("{\"a\": null}").unwrap();
        let h_int = canonical_row_sha256(&int_v);
        let h_str = canonical_row_sha256(&str_v);
        let h_dec = canonical_row_sha256(&dec_v);
        let h_null = canonical_row_sha256(&null_v);
        assert_ne!(h_int, h_str);
        assert_ne!(h_int, h_dec);
        assert_ne!(h_int, h_null);
        assert_ne!(h_str, h_dec);
    }
}
