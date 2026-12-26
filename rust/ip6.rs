//! IPv6 arithmetic on `u128`. Spelling follows RFC 5952, block names the IANA registries.
use crate::ip4::{dotted, err, parse_addr, Result};
use std::net::Ipv6Addr;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct Net6 {
    pub addr: u128,
    pub prefix: u8,
}

pub fn mask(prefix: u8) -> u128 {
    if prefix == 0 { 0 } else { u128::MAX << (128 - prefix) }
}

/// 2^bits in decimal; 2^128 does not fit in a `u128`.
pub fn power(bits: u8) -> String {
    if bits >= 128 { "340282366920938463463374607431768211456".into() } else { (1u128 << bits).to_string() }
}

/// Shortest correct spelling (RFC 5952).
pub fn short(a: u128) -> String {
    Ipv6Addr::from(a).to_string()
}

pub fn groups(a: u128) -> [u16; 8] {
    Ipv6Addr::from(a).segments()
}

pub fn full(a: u128) -> String {
    groups(a).map(|g| format!("{g:04x}")).join(":")
}

/// First and length of the run of zero groups that `::` replaces, if any.
pub fn zero_run(a: u128) -> Option<(usize, usize)> {
    let g = groups(a);
    let mut best = (0, 0);
    let mut i = 0;
    while i < 8 {
        let n = g[i..].iter().take_while(|x| **x == 0).count();
        if n > best.1 {
            best = (i, n);
        }
        i += n.max(1);
    }
    (best.1 > 1).then_some(best)
}

/// Hexadecimal digits (0..32) that the short spelling leaves out.
pub fn hidden(a: u128) -> Vec<usize> {
    let run = zero_run(a);
    let mut out = vec![];
    for (i, g) in groups(a).iter().enumerate() {
        let n = if run.is_some_and(|(s, n)| (s..s + n).contains(&i)) { 4 } else { (g.leading_zeros() as usize / 4).min(3) };
        out.extend(i * 4..i * 4 + n);
    }
    out
}

pub fn parse(text: &str) -> Result<u128> {
    let t = text.trim();
    if t.contains('%') {
        return err("v6_zone", t);
    }
    if t.matches("::").count() > 1 || t.contains(":::") {
        return err("v6_double", t);
    }
    let side = |s: &str| -> Result<Vec<u16>> {
        let mut out = vec![];
        if s.is_empty() {
            return Ok(out);
        }
        let parts: Vec<&str> = s.split(':').collect();
        for (i, p) in parts.iter().enumerate() {
            if p.contains('.') && i + 1 == parts.len() {
                let v4 = parse_addr(p)?;
                out.extend([(v4 >> 16) as u16, v4 as u16]);
            } else if p.is_empty() || !p.bytes().all(|b| b.is_ascii_hexdigit()) {
                return err(if p.is_empty() { "v6_colon" } else { "v6_digit" }, if p.is_empty() { t } else { p });
            } else if p.len() > 4 {
                return err("v6_long", p);
            } else {
                out.push(u16::from_str_radix(p, 16).unwrap());
            }
        }
        Ok(out)
    };
    let g = match t.split_once("::") {
        Some((a, b)) => {
            let (a, b) = (side(a)?, side(b)?);
            if a.len() + b.len() > 7 {
                return err("v6_many", a.len() + b.len());
            }
            let mut g = a.clone();
            g.resize(8 - b.len(), 0);
            g.extend(b);
            g
        }
        None => side(t)?,
    };
    if g.len() != 8 {
        return err("v6_count", g.len());
    }
    Ok(g.iter().fold(0, |x, g| x << 16 | *g as u128))
}

pub fn parse_net(text: &str, default: u8) -> Result<Net6> {
    let (a, p) = match text.trim().split_once('/') {
        Some((a, p)) => match p.trim().parse::<u8>() {
            Ok(n) if n <= 128 && p.trim().bytes().all(|b| b.is_ascii_digit()) => (a, n),
            _ => return err("prefix6_range", p),
        },
        None => (text, default),
    };
    Ok(Net6 { addr: parse(a)?, prefix: p })
}

impl Net6 {
    pub fn new(addr: u128, prefix: u8) -> Self {
        Net6 { addr, prefix }
    }
    pub fn network(self) -> u128 {
        self.addr & mask(self.prefix)
    }
    pub fn last(self) -> u128 {
        self.addr | !mask(self.prefix)
    }
    pub fn contains(self, a: u128) -> bool {
        a & mask(self.prefix) == self.network()
    }
    pub fn cidr(self) -> String {
        format!("{}/{}", short(self.network()), self.prefix)
    }
}

/// Most specific first; `gua` and `reserved6` close the list.
pub const SPECIAL: &[(&str, u8, &str, &str)] = &[
    ("::", 128, "unspecified", "RFC 4291"),
    ("::1", 128, "loopback6", "RFC 4291"),
    ("::ffff:0:0", 96, "mapped", "RFC 4291"),
    ("64:ff9b::", 96, "nat64", "RFC 6052"),
    ("100::", 64, "discard", "RFC 6666"),
    ("64:ff9b:1::", 48, "nat64", "RFC 8215"),
    ("2001::", 32, "teredo", "RFC 4380"),
    ("2001:db8::", 32, "documentation6", "RFC 3849"),
    ("2001::", 23, "ietf6", "RFC 2928"),
    ("3fff::", 20, "documentation6", "RFC 9637"),
    ("2002::", 16, "6to4", "RFC 3056"),
    ("fe80::", 10, "link-local6", "RFC 4291"),
    ("fec0::", 10, "site-local", "RFC 3879"),
    ("ff00::", 8, "multicast6", "RFC 4291"),
    ("fc00::", 7, "ula", "RFC 4193"),
    ("2000::", 3, "gua", "RFC 4291"),
];

pub fn scope(a: u128) -> (&'static str, String, &'static str) {
    for &(net, p, kind, rfc) in SPECIAL {
        let n = Net6::new(net.parse::<Ipv6Addr>().unwrap().into(), p);
        if n.contains(a) {
            return (kind, n.cidr(), rfc);
        }
    }
    ("reserved6", String::new(), "RFC 4291")
}

/// Solicited-node multicast group: ff02::1:ff and the last 24 bits.
pub fn solicited(a: u128) -> u128 {
    0xff02_0000_0000_0000_0000_0001_ff00_0000 | (a & 0xff_ffff)
}

pub fn parse_mac(text: &str) -> Result<[u8; 6]> {
    let hex: String = text.trim().chars().filter(|c| !":-.".contains(*c)).collect();
    if hex.len() != 12 || !hex.bytes().all(|b| b.is_ascii_hexdigit()) {
        return err("mac", text.trim());
    }
    Ok(std::array::from_fn(|i| u8::from_str_radix(&hex[2 * i..2 * i + 2], 16).unwrap()))
}

pub fn mac_text(m: [u8; 6]) -> String {
    m.map(|b| format!("{b:02x}")).join(":")
}

/// Modified EUI-64: ff:fe in the middle, universal/local bit turned over.
pub fn eui64(m: [u8; 6]) -> u64 {
    u64::from_be_bytes([m[0] ^ 2, m[1], m[2], 0xff, 0xfe, m[3], m[4], m[5]])
}

/// The hardware address inside a modified EUI-64 interface identifier.
pub fn mac_of(a: u128) -> Option<[u8; 6]> {
    let b = (a as u64).to_be_bytes();
    (b[3] == 0xff && b[4] == 0xfe).then(|| [b[0] ^ 2, b[1], b[2], b[5], b[6], b[7]])
}

/// The IPv4 address carried inside an IPv6 address.
pub fn inner_v4(a: u128) -> Option<String> {
    match scope(a).0 {
        "mapped" => Some(dotted(a as u32)),
        "nat64" if a >> 32 == 0x0064_ff9b_u128 << 64 => Some(dotted(a as u32)),
        "6to4" => Some(dotted((a >> 80) as u32)),
        _ => None,
    }
}

pub fn cover(start: u128, end: u128) -> Vec<Net6> {
    if start == 0 && end == u128::MAX {
        return vec![Net6::new(0, 0)];
    }
    let mut at = start;
    let mut out = vec![];
    loop {
        let left = end - at + 1;
        let bits = (if at == 0 { 127 } else { at.trailing_zeros().min(127) }).min(left.ilog2());
        out.push(Net6::new(at, (128 - bits) as u8));
        match at.checked_add(1 << bits) {
            Some(n) if n <= end => at = n,
            _ => return out,
        }
    }
}

pub fn aggregate(nets: &[Net6]) -> Vec<Net6> {
    let mut spans: Vec<(u128, u128)> = nets.iter().map(|n| (n.network(), n.last())).collect();
    spans.sort();
    let mut merged: Vec<(u128, u128)> = vec![];
    for (a, b) in spans {
        match merged.last_mut() {
            Some(l) if l.1 == u128::MAX || a <= l.1 + 1 => l.1 = l.1.max(b),
            _ => merged.push((a, b)),
        }
    }
    merged.into_iter().flat_map(|(a, b)| cover(a, b)).collect()
}

pub fn supernet(nets: &[Net6]) -> Net6 {
    let lo = nets.iter().map(|n| n.network()).min().unwrap_or(0);
    let hi = nets.iter().map(|n| n.last()).max().unwrap_or(0);
    let p = (lo ^ hi).leading_zeros() as u8;
    Net6::new(lo & mask(p), p)
}
