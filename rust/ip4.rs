//! IPv4 arithmetic. Everything here is pure integer work on `u32` addresses and prefix lengths 0..=32.

/// A teachable error: `code` selects the message in `content/*.json`, `arg` fills its `{x}`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Error {
    pub code: &'static str,
    pub arg: String,
}

pub type Result<T> = std::result::Result<T, Error>;

pub fn err<T>(code: &'static str, arg: impl ToString) -> Result<T> {
    Err(Error { code, arg: arg.to_string() })
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct Net {
    /// The address as given; host bits may be set.
    pub addr: u32,
    pub prefix: u8,
}

pub fn mask(prefix: u8) -> u32 {
    if prefix == 0 { 0 } else { u32::MAX << (32 - prefix) }
}

pub fn size(prefix: u8) -> u64 {
    1u64 << (32 - prefix)
}

/// Usable host addresses: /31 has two (RFC 3021), /32 one.
pub fn usable(prefix: u8) -> u64 {
    match prefix {
        32 => 1,
        31 => 2,
        p => size(p) - 2,
    }
}

/// Longest prefix that still has room for `hosts` usable addresses plus network and broadcast.
pub fn prefix_for_hosts(hosts: u64) -> Option<u8> {
    (0..=30u8).rev().find(|&p| usable(p) >= hosts)
}

impl Net {
    pub fn new(addr: u32, prefix: u8) -> Self {
        Net { addr, prefix }
    }
    pub fn network(self) -> u32 {
        self.addr & mask(self.prefix)
    }
    pub fn broadcast(self) -> u32 {
        self.addr | !mask(self.prefix)
    }
    pub fn first(self) -> u32 {
        if self.prefix >= 31 { self.network() } else { self.network() + 1 }
    }
    pub fn last(self) -> u32 {
        if self.prefix >= 31 { self.broadcast() } else { self.broadcast() - 1 }
    }
    pub fn contains(self, addr: u32) -> bool {
        addr & mask(self.prefix) == self.network()
    }
    pub fn cidr(self) -> String {
        format!("{}/{}", dotted(self.network()), self.prefix)
    }
}

pub fn dotted(a: u32) -> String {
    let [x, y, z, w] = a.to_be_bytes();
    format!("{x}.{y}.{z}.{w}")
}

pub fn binary(a: u32) -> String {
    a.to_be_bytes().map(|o| format!("{o:08b}")).join(".")
}

/// Strict dotted-decimal parser. Leading zeros are refused because old C libraries read them as octal.
pub fn parse_addr(text: &str) -> Result<u32> {
    let text = text.trim();
    if text.is_empty() {
        return err("empty", "");
    }
    if text.contains(':') {
        return err("mixed_family", text);
    }
    let parts: Vec<&str> = text.split('.').collect();
    if parts.len() != 4 {
        return err("octet_count", parts.len());
    }
    let mut out = 0u32;
    for part in parts {
        if part.is_empty() || !part.bytes().all(|b| b.is_ascii_digit()) {
            return err("octet_chars", part);
        }
        if part.len() > 1 && part.starts_with('0') {
            return err("leading_zero", part);
        }
        match part.parse::<u32>() {
            Ok(n) if n <= 255 => out = out << 8 | n,
            _ => return err("octet_range", part),
        }
    }
    Ok(out)
}

/// `26`, `/26` or `255.255.255.192`.
pub fn parse_prefix(text: &str) -> Result<u8> {
    let t = text.trim().trim_start_matches('/');
    if t.contains('.') {
        let m = parse_addr(t)?;
        let p = m.leading_ones() as u8;
        return if mask(p) == m { Ok(p) } else { err("mask_gap", t) };
    }
    match t.parse::<u32>() {
        Ok(p) if p <= 32 && t.bytes().all(|b| b.is_ascii_digit()) => Ok(p as u8),
        _ => err("prefix_range", t),
    }
}

/// `a.b.c.d/26`, `a.b.c.d 255.255.255.192` or a bare address with `default` as its prefix.
pub fn parse_net(text: &str, default: u8) -> Result<Net> {
    let t = text.trim();
    let split = t.split_once('/').or_else(|| t.split_once(char::is_whitespace));
    match split {
        Some((a, p)) => Ok(Net::new(parse_addr(a)?, parse_prefix(p)?)),
        None => Ok(Net::new(parse_addr(t)?, default)),
    }
}

/// Special-purpose blocks (IANA registry, RFC 6890 and updates), most specific first.
pub const SPECIAL: &[(&str, u8, &str, &str)] = &[
    ("255.255.255.255", 32, "limited-broadcast", "RFC 919"),
    ("192.0.0.0", 24, "ietf", "RFC 6890"),
    ("192.0.2.0", 24, "documentation", "RFC 5737"),
    ("198.51.100.0", 24, "documentation", "RFC 5737"),
    ("203.0.113.0", 24, "documentation", "RFC 5737"),
    ("192.88.99.0", 24, "relay6to4", "RFC 7526"),
    ("192.168.0.0", 16, "private", "RFC 1918"),
    ("169.254.0.0", 16, "link-local", "RFC 3927"),
    ("198.18.0.0", 15, "benchmark", "RFC 2544"),
    ("172.16.0.0", 12, "private", "RFC 1918"),
    ("100.64.0.0", 10, "cgnat", "RFC 6598"),
    ("0.0.0.0", 8, "this-network", "RFC 791"),
    ("10.0.0.0", 8, "private", "RFC 1918"),
    ("127.0.0.0", 8, "loopback", "RFC 1122"),
    ("224.0.0.0", 4, "multicast", "RFC 5771"),
    ("240.0.0.0", 4, "reserved", "RFC 1112"),
];

/// (kind, block, RFC); ordinary addresses are `public` with no block.
pub fn scope(addr: u32) -> (&'static str, String, &'static str) {
    for &(net, p, kind, rfc) in SPECIAL {
        let n = Net::new(parse_addr(net).unwrap(), p);
        if n.contains(addr) {
            return (kind, n.cidr(), rfc);
        }
    }
    ("public", String::new(), "")
}

pub fn class(addr: u32) -> char {
    match addr.leading_ones() {
        0 => 'A',
        1 => 'B',
        2 => 'C',
        3 => 'D',
        _ => 'E',
    }
}

/// Fewest CIDR blocks covering exactly the addresses `start..=end`.
pub fn cover(start: u32, end: u32) -> Vec<Net> {
    let (mut at, end) = (start as u64, end as u64);
    let mut out = vec![];
    while at <= end {
        let align = if at == 0 { 32 } else { at.trailing_zeros().min(32) };
        let fit = (end - at + 1).ilog2();
        let bits = align.min(fit);
        out.push(Net::new(at as u32, (32 - bits) as u8));
        at += 1u64 << bits;
    }
    out
}

/// Exact aggregation: the fewest blocks that hold the same addresses.
pub fn aggregate(nets: &[Net]) -> Vec<Net> {
    let mut spans: Vec<(u32, u32)> = nets.iter().map(|n| (n.network(), n.broadcast())).collect();
    spans.sort();
    let mut merged: Vec<(u32, u32)> = vec![];
    for (a, b) in spans {
        match merged.last_mut() {
            Some(l) if a as u64 <= l.1 as u64 + 1 => l.1 = l.1.max(b),
            _ => merged.push((a, b)),
        }
    }
    merged.into_iter().flat_map(|(a, b)| cover(a, b)).collect()
}

/// The single smallest block that contains every given block.
pub fn supernet(nets: &[Net]) -> Net {
    let lo = nets.iter().map(|n| n.network()).min().unwrap_or(0);
    let hi = nets.iter().map(|n| n.broadcast()).max().unwrap_or(0);
    let p = (lo ^ hi).leading_zeros() as u8;
    Net::new(lo & mask(p), p)
}

pub struct Alloc {
    pub need: usize,
    pub net: Net,
}

/// Biggest first: every block then starts on its own boundary without gaps.
pub fn vlsm(parent: Net, hosts: &[u64]) -> std::result::Result<(Vec<Alloc>, Vec<Net>), usize> {
    let mut order: Vec<usize> = (0..hosts.len()).collect();
    order.sort_by_key(|&i| std::cmp::Reverse(hosts[i]));
    let end = parent.broadcast() as u64;
    let mut at = parent.network() as u64;
    let mut out = vec![];
    for i in order {
        let p = prefix_for_hosts(hosts[i]).filter(|&p| p >= parent.prefix).ok_or(i)?;
        if at + size(p) - 1 > end {
            return Err(i);
        }
        out.push(Alloc { need: i, net: Net::new(at as u32, p) });
        at += size(p);
    }
    let free = if at <= end { cover(at as u32, end as u32) } else { vec![] };
    Ok((out, free))
}
