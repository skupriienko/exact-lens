#![forbid(unsafe_code)]

mod canon_hash;
mod rational;

use std::io::{self, BufRead as _, Write as _};

use canon_hash::{canonical_row_sha256, parse_json, JsonVal};
use rational::{DimVector, ExactRational, RationalError, DIM_LEN};

const MAX_LINE_BYTES: usize = 4_194_304;

fn err_json(code: &str, msg: &str) -> String {
    format!(
        "{{\"ok\":false,\"error\":\"{}\",\"message\":\"{}\"}}",
        escape_json(code),
        escape_json(msg)
    )
}

fn escape_json(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c => out.push(c),
        }
    }
    out
}

fn parse_dim(val: &JsonVal) -> Result<DimVector, String> {
    let arr = val.as_arr().ok_or("dim must be array")?;
    if arr.len() != DIM_LEN {
        return Err("dim must have length 8".to_string());
    }
    let mut out = [0i32; DIM_LEN];
    for (idx, item) in arr.iter().enumerate() {
        let v = item.as_i128().ok_or("dim element must be int")?;
        out[idx] = i32::try_from(v).map_err(|_| "dim element out of i32 range".to_string())?;
    }
    Ok(DimVector(out))
}

fn parse_rational(val: &JsonVal) -> Result<ExactRational, String> {
    let num = val
        .get("num")
        .and_then(JsonVal::as_i128)
        .ok_or("missing num")?;
    let den = val
        .get("den")
        .and_then(JsonVal::as_i128)
        .ok_or("missing den")?;
    let dim = parse_dim(val.get("dim").ok_or("missing dim")?)?;
    ExactRational::new(num, den, dim).map_err(|e| e.to_string())
}

fn format_rational(r: ExactRational) -> String {
    let dims: Vec<String> = r.dim.0.iter().map(ToString::to_string).collect();
    format!(
        "{{\"ok\":true,\"num\":\"{}\",\"den\":\"{}\",\"dim\":[{}]}}",
        r.num,
        r.den,
        dims.join(",")
    )
}

fn handle_eval_exact(req: &JsonVal) -> String {
    let op = req.get("op").and_then(JsonVal::as_str).unwrap_or("");
    let lhs = match req.get("lhs").map(parse_rational) {
        Some(Ok(v)) => v,
        Some(Err(e)) => return err_json(&e, &e),
        None => return err_json("INVALID_REQUEST", "missing lhs"),
    };
    if op == "pow" {
        let exp_i128 = match req.get("exp").and_then(JsonVal::as_i128) {
            Some(v) => v,
            None => return err_json("INVALID_REQUEST", "missing integer exp"),
        };
        let Ok(exp) = i32::try_from(exp_i128) else {
            return err_json("OVERFLOW_BLACK", "exponent overflow");
        };
        return match lhs.checked_pow(exp) {
            Ok(res) => format_rational(res),
            Err(e) => err_json(&e.to_string(), "rational pow failed"),
        };
    }
    let rhs = match req.get("rhs").map(parse_rational) {
        Some(Ok(v)) => v,
        Some(Err(e)) => return err_json(&e, &e),
        None => return err_json("INVALID_REQUEST", "missing rhs"),
    };
    let res = match op {
        "add" => lhs.checked_add(rhs),
        "sub" => lhs.checked_sub(rhs),
        "mul" => lhs.checked_mul(rhs),
        "div" => lhs.checked_div(rhs),
        _ => return err_json("UNKNOWN_OP", "unsupported rational op"),
    };
    match res {
        Ok(val) => format_rational(val),
        Err(e) => err_json(&e.to_string(), "rational op failed"),
    }
}

fn handle_check_dim(req: &JsonVal) -> String {
    let op = req.get("op").and_then(JsonVal::as_str).unwrap_or("");
    let lhs = match req.get("lhs").map(parse_dim) {
        Some(Ok(v)) => v,
        Some(Err(e)) => return err_json("INVALID_DIM", &e),
        None => return err_json("INVALID_REQUEST", "missing lhs"),
    };
    let rhs = match req.get("rhs").map(parse_dim) {
        Some(Ok(v)) => v,
        Some(Err(e)) => return err_json("INVALID_DIM", &e),
        None => return err_json("INVALID_REQUEST", "missing rhs"),
    };
    let res = match op {
        "add" | "sub" => {
            if lhs == rhs {
                Ok(lhs)
            } else {
                Err(RationalError::DimensionMismatch)
            }
        }
        "mul" => lhs.add(rhs),
        "div" => lhs.sub(rhs),
        _ => return err_json("UNKNOWN_OP", "unsupported dim op"),
    };
    match res {
        Ok(d) => {
            let dims: Vec<String> = d.0.iter().map(ToString::to_string).collect();
            format!("{{\"ok\":true,\"dim\":[{}]}}", dims.join(","))
        }
        Err(e) => err_json(&e.to_string(), "dimension check failed"),
    }
}

fn handle_verify_batch(req: &JsonVal) -> String {
    let pairs = match req.get("pairs").and_then(JsonVal::as_arr) {
        Some(p) => p,
        None => return err_json("INVALID_REQUEST", "missing pairs array"),
    };
    for (idx, pair) in pairs.iter().enumerate() {
        let Some(orig) = pair.get("orig") else {
            return err_json("INVALID_REQUEST", "pair missing orig");
        };
        let Some(roundtrip) = pair.get("roundtrip") else {
            return err_json("INVALID_REQUEST", "pair missing roundtrip");
        };
        let h_orig = canonical_row_sha256(orig);
        let h_rt = canonical_row_sha256(roundtrip);
        if h_orig != h_rt {
            return format!(
                "{{\"ok\":true,\"match\":false,\"mismatch_index\":{idx},\"orig_sha256\":\"{h_orig}\",\"roundtrip_sha256\":\"{h_rt}\"}}"
            );
        }
    }
    format!("{{\"ok\":true,\"match\":true,\"checked\":{}}}", pairs.len())
}

fn dispatch_line(line: &str) -> String {
    let req = match parse_json(line) {
        Ok(v) => v,
        Err(e) => return err_json("PARSE_ERROR", &e),
    };
    let cmd = req.get("cmd").and_then(JsonVal::as_str).unwrap_or("");
    match cmd {
        "ping" => "{\"ok\":true,\"pong\":true,\"worker\":\"exact-lens-worker\"}".to_string(),
        "eval_exact_rational" => handle_eval_exact(&req),
        "check_dim_vector" => handle_check_dim(&req),
        "canonical_row_sha256" => match req.get("row") {
            Some(row) => format!("{{\"ok\":true,\"sha256\":\"{}\"}}", canonical_row_sha256(row)),
            None => err_json("INVALID_REQUEST", "missing row"),
        },
        "verify_roundtrip_batch" => handle_verify_batch(&req),
        _ => err_json("UNKNOWN_CMD", "unsupported worker command"),
    }
}

fn main() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    let mut reader = io::BufReader::new(stdin.lock());
    let mut buf = Vec::new();
    loop {
        buf.clear();
        let n = match reader.read_until(b'\n', &mut buf) {
            Ok(0) => break,
            Ok(n) => n,
            Err(_) => break,
        };
        if n > MAX_LINE_BYTES {
            let _ = writeln!(out, "{}", err_json("PAYLOAD_TOO_LARGE", "line exceeds 4 MiB"));
            let _ = out.flush();
            continue;
        }
        let Ok(line) = std::str::from_utf8(&buf) else {
            let _ = writeln!(out, "{}", err_json("INVALID_UTF8", "stdin must be utf-8"));
            let _ = out.flush();
            continue;
        };
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let _ = writeln!(out, "{}", dispatch_line(trimmed));
        let _ = out.flush();
    }
}

#[cfg(test)]
mod tests {
    use super::dispatch_line;

    #[test]
    fn test_dispatch_ping_and_hash() {
        let pong = dispatch_line("{\"cmd\":\"ping\"}");
        assert!(pong.contains("\"pong\":true"));
        let hashed = dispatch_line("{\"cmd\":\"canonical_row_sha256\",\"row\":{\"a\":1}}");
        assert!(hashed.contains("\"ok\":true"));
        assert!(hashed.contains("\"sha256\":\""));
    }

    #[test]
    fn test_dispatch_roundtrip_batch() {
        let ok = dispatch_line(
            "{\"cmd\":\"verify_roundtrip_batch\",\"pairs\":[{\"orig\":{\"k\":1},\"roundtrip\":{\"k\":1}}]}",
        );
        assert!(ok.contains("\"match\":true"));
        let fail = dispatch_line(
            "{\"cmd\":\"verify_roundtrip_batch\",\"pairs\":[{\"orig\":{\"k\":1},\"roundtrip\":{\"k\":\"1\"}}]}",
        );
        assert!(fail.contains("\"match\":false"));
    }
}
