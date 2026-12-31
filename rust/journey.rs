//! Packets on their way through a small network, one step at a time. Headers are real: lengths, fragments and
//! checksums are calculated here, and every field that differs from the packet before is marked.
//!
//!   laptop --+                       link with a smaller MTU
//!            +-- switch -- router 1 ------------------------ router 2 -- server
//!   second --+
use crate::content::{fill, section, text};
use crate::ip4::{err, parse_addr, Result};
use crate::ip6;
use serde_json::{json, Value};

pub const V4: &[&str] = &["dhcp", "arp", "web", "ttl", "mtu", "spoof"];
pub const V6: &[&str] = &["slaac", "ndp", "web6", "hop", "pmtu", "rogue"];

// hardware addresses, by the last two bytes
const PC: &str = "02:00:00:00:00:10";
const SECOND: &str = "02:00:00:00:00:20";
const R1: &str = "02:00:00:00:00:01";
const R1_OUT: &str = "02:00:00:00:02:07";
const R2: &str = "02:00:00:00:02:01";
const R2_OUT: &str = "02:00:00:00:03:01";
const SERVER: &str = "02:00:00:00:03:80";
const ALL: &str = "ff:ff:ff:ff:ff:ff";

const A4: [&str; 4] = ["192.168.1.10", "192.168.1.20", "192.168.1.1", "198.51.100.80"];
const OUT4: &str = "203.0.113.7";
const ISP4: &str = "203.0.113.1";
const A6: [&str; 4] = ["2001:db8:a:1::10", "2001:db8:a:1::20", "fe80::1", "2001:db8:b::80"];
const ISP6: &str = "2001:db8:ff::1";
const LL6: &str = "fe80::10";

fn field(key: &str, bits: u32, value: impl ToString, raw: u128) -> Value {
    let hex = format!("{:0w$x}", raw, w = bits.div_ceil(4) as usize);
    json!({"key": key, "bits": bits, "value": value.to_string(), "hex": hex})
}

fn mac(text: &str) -> u128 {
    ip6::parse_mac(text).unwrap().iter().fold(0, |a, b| a << 8 | *b as u128)
}

/// One's complement sum of 16-bit words (RFC 1071).
pub fn checksum(words: &[u16]) -> u16 {
    let mut sum: u32 = words.iter().map(|w| *w as u32).sum();
    while sum >> 16 != 0 {
        sum = (sum & 0xFFFF) + (sum >> 16);
    }
    !(sum as u16)
}

#[derive(Clone)]
struct Ip {
    src: String,
    dst: String,
    ttl: u8,
    proto: u8,
    /// Everything after the header, in bytes.
    load: u16,
    id: u16,
    df: bool,
    more: bool,
    /// In units of 8 bytes.
    offset: u16,
}

fn ip(src: &str, dst: &str, ttl: u8, proto: u8, load: u16) -> Ip {
    Ip { src: src.into(), dst: dst.into(), ttl, proto, load, id: 0x1C46, df: false, more: false, offset: 0 }
}

impl Ip {
    fn protocol(&self) -> String {
        let name = match self.proto { 1 => "ICMP", 6 => "TCP", 17 => "UDP", 44 => "Fragment", 58 => "ICMPv6", _ => "?" };
        format!("{} {name}", self.proto)
    }

    fn header(&self) -> Vec<Value> {
        if self.src.contains(':') || self.dst.contains(':') {
            let (s, d) = (ip6::parse(&self.src).unwrap(), ip6::parse(&self.dst).unwrap());
            return vec![field("version", 4, 6, 6), field("class", 8, 0, 0), field("flow", 20, 0, 0),
                        field("payload", 16, self.load, self.load as u128), field("next", 8, self.protocol(), self.proto as u128),
                        field("hop", 8, self.ttl, self.ttl as u128), field("src", 128, &self.src, s), field("dst", 128, &self.dst, d)];
        }
        let (s, d) = (parse_addr(&self.src).unwrap(), parse_addr(&self.dst).unwrap());
        let length = 20 + self.load;
        let flags = (self.df as u16) << 1 | self.more as u16;
        let sum = checksum(&[0x4500, length, self.id, flags << 13 | self.offset, (self.ttl as u16) << 8 | self.proto as u16,
                             (s >> 16) as u16, s as u16, (d >> 16) as u16, d as u16]);
        let named = match (self.df, self.more) { (true, _) => "DF", (_, true) => "MF", _ => "0" };
        vec![field("version", 4, 4, 4), field("ihl", 4, 5, 5), field("dscp", 8, 0, 0), field("length", 16, length, length as u128),
             field("id", 16, format!("0x{:04x}", self.id), self.id as u128), field("flags", 3, named, flags as u128),
             field("offset", 13, self.offset, self.offset as u128), field("ttl", 8, self.ttl, self.ttl as u128),
             field("protocol", 8, self.protocol(), self.proto as u128), field("checksum", 16, format!("0x{sum:04x}"), sum as u128),
             field("src", 32, &self.src, s as u128), field("dst", 32, &self.dst, d as u128)]
    }
}

fn ether(src: &str, dst: &str, kind: u16) -> Vec<Value> {
    let name = match kind { 0x0800 => "IPv4", 0x0806 => "ARP", _ => "IPv6" };
    vec![field("mac_dst", 48, dst, mac(dst)), field("mac_src", 48, src, mac(src)), field("ethertype", 16, format!("0x{kind:04x} {name}"), kind as u128)]
}

/// What a step does, beyond its texts.
#[derive(Default)]
struct Do {
    /// Where the packet travels; several paths when a switch copies it to everybody.
    paths: Vec<Vec<&'static str>>,
    /// Which device thinks or changes something when nothing travels.
    at: Vec<&'static str>,
    packet: Option<Value>,
    /// data, control or bad: decides the colour.
    tone: &'static str,
    dropped: bool,
    /// The same packet as in the step before, one link further: mark what a router changed.
    follows: bool,
}

struct Story {
    steps: Vec<Value>,
    last: Value,
    neighbours: Vec<(String, String)>,
    nat: Vec<(String, String)>,
    config: Vec<(String, String)>,
}

impl Story {
    fn new() -> Self {
        Story { steps: vec![], last: Value::Null, neighbours: vec![], nat: vec![], config: vec![] }
    }

    fn learn(&mut self, ip: &str, mac: &str) {
        self.neighbours.retain(|x| x.0 != ip);
        self.neighbours.push((ip.into(), mac.into()));
    }

    fn step(&mut self, d: Do) {
        let mut packet = d.packet.unwrap_or(Value::Null);
        let mut changed = vec![];
        if d.follows {
            for part in ["ether", "ip"] {
                for (a, b) in self.last[part].as_array().into_iter().flatten().zip(packet[part].as_array().into_iter().flatten()) {
                    if a["hex"] != b["hex"] {
                        changed.push(b["key"].clone());
                    }
                }
            }
            if self.last["content"] != packet["content"] {
                changed.push(json!("content"));
            }
        }
        if !packet.is_null() {
            packet["changed"] = json!(changed);
            self.last = packet.clone();
        }
        let table = |rows: &[(String, String)]| rows.iter().map(|r| json!([r.0, r.1])).collect::<Vec<_>>();
        self.steps.push(json!({"paths": d.paths, "at": d.at, "packet": packet, "tone": if d.tone.is_empty() { "data" } else { d.tone },
            "dropped": d.dropped, "neighbours": table(&self.neighbours), "nat": table(&self.nat), "config": table(&self.config)}));
    }

    fn think(&mut self, at: &'static str) {
        self.step(Do { at: vec![at], ..Do::default() });
    }
}

/// An IP packet in its frame. `content` says what it carries.
fn packet(src: &str, dst: &str, ip: &Ip, content: &str) -> Value {
    let six = ip.dst.contains(':');
    json!({"family": if six { 6 } else { 4 }, "ether": ether(src, dst, if six { 0x86DD } else { 0x0800 }), "ip": ip.header(),
           "content": content, "size": ip.load + if six { 40 } else { 20 }})
}

fn arp(src: &str, dst: &str, op: u8, sender: (&str, &str), target: (&str, &str)) -> Value {
    let a = |t: &str| parse_addr(t).unwrap() as u128;
    let name = if op == 1 { "1 request" } else { "2 reply" };
    json!({"family": 4, "ether": ether(src, dst, 0x0806), "ip": [], "size": 28, "content": if op == 1 { "ARP request" } else { "ARP reply" },
           "arp": [field("arp_op", 16, name, op as u128), field("arp_smac", 48, sender.0, mac(sender.0)), field("arp_sip", 32, sender.1, a(sender.1)),
                   field("arp_tmac", 48, target.0, mac(target.0)), field("arp_tip", 32, target.1, a(target.1))]})
}

fn fragment_header(p: &mut Value, next: u8, offset: u16, more: bool) {
    p["ext"] = json!([field("f_next", 8, format!("{next} UDP"), next as u128), field("f_reserved", 8, 0, 0), field("f_offset", 13, offset, offset as u128),
                      field("f_res", 2, 0, 0), field("f_more", 1, more as u8, more as u128), field("f_id", 32, "0x0000a3f1", 0xA3F1)]);
}

/// The Ethernet address of an IPv6 multicast group: 33:33 and its last 32 bits (RFC 2464).
fn group_mac(group: &str) -> String {
    let [a, b, c, d] = (ip6::parse(group).unwrap() as u32).to_be_bytes();
    format!("33:33:{a:02x}:{b:02x}:{c:02x}:{d:02x}")
}

fn asks(target: &str) -> String {
    ip6::short(ip6::solicited(ip6::parse(target).unwrap()))
}

const FLOOD: [&[&str]; 2] = [&["pc", "switch", "second"], &["pc", "switch", "r1"]];

fn way(paths: &[&[&'static str]]) -> Vec<Vec<&'static str>> {
    paths.iter().map(|p| p.to_vec()).collect()
}

fn dhcp() -> Story {
    let mut s = Story::new();
    s.think("pc");
    let c = |name: &str| format!("UDP 68 > 67, {name}");
    let up = ip("0.0.0.0", "255.255.255.255", 64, 17, 308);
    let down = ip(A4[2], A4[0], 64, 17, 308);
    let d = |n: &str| format!("UDP 67 > 68, {n}");
    s.step(Do { paths: way(&FLOOD), packet: Some(packet(PC, ALL, &up, &c("DHCP Discover"))), tone: "control", ..Do::default() });
    s.step(Do { paths: way(&[&["r1", "switch", "pc"]]), packet: Some(packet(R1, PC, &down, &d("DHCP Offer 192.168.1.10"))), tone: "control", ..Do::default() });
    s.step(Do { paths: way(&FLOOD), packet: Some(packet(PC, ALL, &up, &c("DHCP Request 192.168.1.10"))), tone: "control", ..Do::default() });
    s.config = [("IP", "192.168.1.10/24"), ("Gateway", A4[2]), ("DNS", A4[2]), ("Lease", "86400 s")].map(|x| (x.0.into(), x.1.into())).to_vec();
    s.step(Do { paths: way(&[&["r1", "switch", "pc"]]), packet: Some(packet(R1, PC, &down, &d("DHCP Ack 192.168.1.10"))), tone: "control", ..Do::default() });
    s.step(Do { paths: way(&FLOOD), packet: Some(arp(PC, ALL, 1, (PC, "0.0.0.0"), ("00:00:00:00:00:00", A4[0]))), tone: "control", ..Do::default() });
    s
}

/// Ask for a hardware address and learn it: ARP or Neighbour Discovery.
fn resolve(s: &mut Story, six: bool, target: &str, owner: &'static str, owner_mac: &str) {
    let (q, a) = if six {
        let group = asks(target);
        (packet(PC, &group_mac(&group), &ip(A6[0], &group, 255, 58, 32), &format!("Neighbor Solicitation (135): who has {target}?")),
         packet(owner_mac, PC, &ip(target, A6[0], 255, 58, 32), &format!("Neighbor Advertisement (136): {target} is at {owner_mac}")))
    } else {
        (arp(PC, ALL, 1, (PC, A4[0]), ("00:00:00:00:00:00", target)), arp(owner_mac, PC, 2, (owner_mac, target), (PC, A4[0])))
    };
    s.step(Do { paths: way(&FLOOD), packet: Some(q), tone: "control", ..Do::default() });
    s.learn(target, owner_mac);
    s.step(Do { paths: vec![vec![owner, "switch", "pc"]], packet: Some(a), tone: "control", ..Do::default() });
}

fn next_door(six: bool) -> Story {
    let mut s = Story::new();
    let (a, proto, load) = if six { (A6, 58, 64) } else { (A4, 1, 64) };
    s.think("pc");
    resolve(&mut s, six, a[1], "second", SECOND);
    s.step(Do { paths: way(&[&["pc", "switch", "second"]]), packet: Some(packet(PC, SECOND, &ip(a[0], a[1], 64, proto, load), "Echo Request (ping)")), ..Do::default() });
    s.step(Do { paths: way(&[&["second", "switch", "pc"]]), packet: Some(packet(SECOND, PC, &ip(a[1], a[0], 64, proto, load), "Echo Reply")), ..Do::default() });
    s
}

fn web(six: bool) -> Story {
    let mut s = Story::new();
    let a = if six { A6 } else { A4 };
    s.think("pc");
    resolve(&mut s, six, a[2], "r1", R1);
    let ask = |port: u16| format!("TCP {port} > 443, SYN");
    let answer = |port: u16| format!("TCP 443 > {port}, SYN ACK");
    let mut p = ip(a[0], a[3], 64, 6, 20);
    s.step(Do { paths: way(&[&["pc", "switch", "r1"]]), packet: Some(packet(PC, R1, &p, &ask(51000))), ..Do::default() });
    let outside = if six { A6[0] } else { OUT4 };
    let port = if six { 51000 } else { 40001 };
    if !six {
        s.nat.push((format!("{}:51000", a[0]), format!("{OUT4}:40001")));
    }
    p = Ip { src: outside.into(), ttl: 63, ..p };
    s.step(Do { paths: way(&[&["r1", "r2"]]), packet: Some(packet(R1_OUT, R2, &p, &ask(port))), follows: true, ..Do::default() });
    p.ttl = 62;
    s.step(Do { paths: way(&[&["r2", "server"]]), packet: Some(packet(R2_OUT, SERVER, &p, &ask(port))), follows: true, ..Do::default() });
    let mut p = ip(a[3], outside, 63, 6, 20);
    p.id = 0x7A10;
    s.step(Do { paths: way(&[&["server", "r2", "r1"]]), packet: Some(packet(R2, R1_OUT, &p, &answer(port))), ..Do::default() });
    p = Ip { dst: a[0].into(), ttl: 62, ..p };
    s.step(Do { paths: way(&[&["r1", "switch", "pc"]]), packet: Some(packet(R1, PC, &p, &answer(51000))), follows: true, ..Do::default() });
    s
}

fn trace(six: bool) -> Story {
    let mut s = Story::new();
    let (a, proto, isp, load) = if six { (A6, 58, ISP6, 40) } else { (A4, 1, ISP4, 40) };
    let r1 = if six { "2001:db8:a:1::1" } else { A4[2] };
    // the error carries the start of the packet that died
    let error = if six { 8 + 40 + load } else { 8 + 20 + 8 };
    let probe = |ttl| ip(a[0], a[3], ttl, proto, load);
    let name = if six { "Time Exceeded (type 3)" } else { "Time Exceeded (type 11)" };
    s.learn(a[2], R1);
    s.step(Do { paths: way(&[&["pc", "switch", "r1"]]), packet: Some(packet(PC, R1, &probe(1), "Echo Request 1")), dropped: true, ..Do::default() });
    s.step(Do { paths: way(&[&["r1", "switch", "pc"]]), packet: Some(packet(R1, PC, &ip(r1, a[0], 64, proto, error), name)), tone: "control", ..Do::default() });
    s.step(Do { paths: way(&[&["pc", "switch", "r1", "r2"]]), packet: Some(packet(PC, R1, &probe(2), "Echo Request 2")), dropped: true, ..Do::default() });
    s.step(Do { paths: way(&[&["r2", "r1", "switch", "pc"]]), packet: Some(packet(R1, PC, &ip(isp, a[0], 63, proto, error), name)), tone: "control", ..Do::default() });
    s.step(Do { paths: way(&[&["pc", "switch", "r1", "r2", "server"]]), packet: Some(packet(PC, R1, &probe(3), "Echo Request 3")), ..Do::default() });
    s.step(Do { paths: way(&[&["server", "r2", "r1", "switch", "pc"]]), packet: Some(packet(R1, PC, &ip(a[3], a[0], 62, proto, load), "Echo Reply 3")), ..Do::default() });
    s
}

const MTU: u16 = 1400;

/// Sizes and offsets of the fragments of `load` bytes; `head` is what each one repeats.
pub fn fragments(load: u16, head: u16, mtu: u16) -> Vec<(u16, u16, bool)> {
    let most = (mtu - head) / 8 * 8;
    let mut out = vec![];
    let mut done = 0;
    while done < load {
        // the last one need not be a multiple of 8
        let n = if load - done <= mtu - head { load - done } else { most };
        done += n;
        out.push((n, (done - n) / 8, done < load));
    }
    out
}

fn mtu4() -> Story {
    let mut s = Story::new();
    s.learn(A4[2], R1);
    let big = ip(A4[0], A4[3], 64, 17, 1480);
    let c = "UDP 5000 > 6000, 1472 bytes";
    s.step(Do { paths: way(&[&["pc", "switch", "r1"]]), packet: Some(packet(PC, R1, &big, c)), ..Do::default() });
    s.think("r1");
    for (i, (n, offset, more)) in fragments(1480, 20, MTU).into_iter().enumerate() {
        let part = Ip { src: OUT4.into(), ttl: 62, load: n, offset, more, ..big.clone() };
        s.step(Do { paths: way(&[&["r1", "r2", "server"]]), packet: Some(packet(R2_OUT, SERVER, &part, &format!("UDP, part {}: {n} bytes", i + 1))),
                    follows: true, ..Do::default() });
    }
    s.think("server");
    let whole = Ip { df: true, id: 0x1C47, ..big.clone() };
    s.step(Do { paths: way(&[&["pc", "switch", "r1"]]), packet: Some(packet(PC, R1, &whole, c)), dropped: true, ..Do::default() });
    s.step(Do { paths: way(&[&["r1", "switch", "pc"]]), packet: Some(packet(R1, PC, &ip(A4[2], A4[0], 64, 1, 36), "Destination Unreachable (3/4): next-hop MTU 1400")),
                tone: "control", ..Do::default() });
    s.config.push(("MTU 198.51.100.80".into(), "1400".into()));
    let fits = Ip { load: 1380, id: 0x1C48, ..whole };
    s.step(Do { paths: way(&[&["pc", "switch", "r1", "r2", "server"]]), packet: Some(packet(PC, R1, &fits, "UDP 5000 > 6000, 1372 bytes")), ..Do::default() });
    s
}

fn pmtu6() -> Story {
    let mut s = Story::new();
    s.learn(A6[2], R1);
    let big = ip(A6[0], A6[3], 64, 17, 1460);
    let c = "UDP 5000 > 6000, 1452 bytes";
    s.step(Do { paths: way(&[&["pc", "switch", "r1"]]), packet: Some(packet(PC, R1, &big, c)), dropped: true, ..Do::default() });
    // as much of the packet as fits into 1280 bytes comes back with the error
    s.step(Do { paths: way(&[&["r1", "switch", "pc"]]), packet: Some(packet(R1, PC, &ip("2001:db8:a:1::1", A6[0], 64, 58, 1240), "Packet Too Big (type 2): MTU 1400")),
                tone: "control", ..Do::default() });
    s.config.push((format!("MTU {}", A6[3]), "1400".into()));
    s.think("pc");
    for (i, (n, offset, more)) in fragments(1460, 48, MTU).into_iter().enumerate() {
        let part = Ip { load: 8 + n, proto: 44, ..big.clone() };
        let mut p = packet(PC, R1, &part, &format!("UDP, part {}: {n} bytes", i + 1));
        fragment_header(&mut p, 17, offset, more);
        s.step(Do { paths: way(&[&["pc", "switch", "r1", "r2", "server"]]), packet: Some(p), ..Do::default() });
    }
    s.think("server");
    s.config.clear();
    s.step(Do { paths: way(&[&["pc", "switch", "r1"]]), packet: Some(packet(PC, R1, &big, c)), tone: "bad", dropped: true, ..Do::default() });
    s
}

fn spoof() -> Story {
    let mut s = Story::new();
    s.learn(A4[2], R1);
    s.think("pc");
    s.learn(A4[2], SECOND);
    s.step(Do { paths: way(&[&["second", "switch", "pc"]]), packet: Some(arp(SECOND, PC, 2, (SECOND, A4[2]), (PC, A4[0]))), tone: "bad", ..Do::default() });
    let p = ip(A4[0], A4[3], 64, 6, 20);
    let c = "TCP 51000 > 443, SYN";
    s.step(Do { paths: way(&[&["pc", "switch", "second"]]), packet: Some(packet(PC, SECOND, &p, c)), tone: "bad", ..Do::default() });
    s.step(Do { paths: way(&[&["second", "switch", "r1"]]), packet: Some(packet(SECOND, R1, &p, c)), tone: "bad", follows: true, ..Do::default() });
    s.learn(A4[2], R1);
    s.step(Do { paths: way(&[&["second", "switch"]]), packet: Some(arp(SECOND, PC, 2, (SECOND, A4[2]), (PC, A4[0]))), tone: "bad", dropped: true, ..Do::default() });
    s
}

fn slaac() -> Story {
    let mut s = Story::new();
    s.think("pc");
    let check = |target: &str| {
        let group = asks(target);
        packet(PC, &group_mac(&group), &ip("::", &group, 255, 58, 24), &format!("Neighbor Solicitation (135): who has {target}?"))
    };
    s.step(Do { paths: way(&FLOOD), packet: Some(check(LL6)), tone: "control", ..Do::default() });
    s.config.push(("Link-local".into(), LL6.into()));
    s.step(Do { paths: way(&FLOOD), packet: Some(packet(PC, &group_mac("ff02::2"), &ip(LL6, "ff02::2", 255, 58, 16), "Router Solicitation (133)")), tone: "control", ..Do::default() });
    s.config.push(("Prefix".into(), "2001:db8:a:1::/64".into()));
    s.config.push(("Gateway".into(), A6[2].into()));
    s.learn(A6[2], R1);
    s.step(Do { paths: way(&[&["r1", "switch", "pc"], &["r1", "switch", "second"]]),
                packet: Some(packet(R1, &group_mac("ff02::1"), &ip(A6[2], "ff02::1", 255, 58, 56), "Router Advertisement (134): 2001:db8:a:1::/64")), tone: "control", ..Do::default() });
    s.step(Do { paths: way(&FLOOD), packet: Some(check(A6[0])), tone: "control", ..Do::default() });
    s.config.push(("Global".into(), A6[0].into()));
    s.think("pc");
    s
}

fn rogue() -> Story {
    let mut s = Story::new();
    s.learn(A6[2], R1);
    s.config.push(("Gateway".into(), A6[2].into()));
    s.think("pc");
    s.config = vec![("Gateway".into(), "fe80::20".into())];
    s.learn("fe80::20", SECOND);
    let ra = packet(SECOND, &group_mac("ff02::1"), &ip("fe80::20", "ff02::1", 255, 58, 56), "Router Advertisement (134): preference high");
    s.step(Do { paths: way(&[&["second", "switch", "pc"], &["second", "switch", "r1"]]), packet: Some(ra.clone()), tone: "bad", ..Do::default() });
    let p = ip(A6[0], A6[3], 64, 6, 20);
    let c = "TCP 51000 > 443, SYN";
    s.step(Do { paths: way(&[&["pc", "switch", "second"]]), packet: Some(packet(PC, SECOND, &p, c)), tone: "bad", ..Do::default() });
    s.step(Do { paths: way(&[&["second", "switch", "r1"]]), packet: Some(packet(SECOND, R1, &Ip { ttl: 63, ..p }, c)), tone: "bad", follows: true, ..Do::default() });
    s.config = vec![("Gateway".into(), A6[2].into())];
    s.neighbours.pop();
    s.step(Do { paths: way(&[&["second", "switch"]]), packet: Some(ra), tone: "bad", dropped: true, ..Do::default() });
    s
}

/// `{"op":"journey","name":"web"}`; without a name the list of journeys.
pub fn journey(name: &str, lang: &str) -> Result<Value> {
    let words = &section(lang, "journeys")["stories"];
    if name.is_empty() {
        let list = |names: &[&str], family: u8| names.iter()
            .map(|n| json!({"id": n, "family": family, "title": words[n]["title"], "summary": words[n]["summary"]})).collect::<Vec<_>>();
        let all = [list(V4, 4), list(V6, 6)].concat();
        return Ok(json!({"journeys": all}));
    }
    let six = V6.contains(&name);
    let mut story = match name {
        "dhcp" => dhcp(),
        "arp" => next_door(false),
        "ndp" => next_door(true),
        "web" => web(false),
        "web6" => web(true),
        "ttl" => trace(false),
        "hop" => trace(true),
        "mtu" => mtu4(),
        "pmtu" => pmtu6(),
        "spoof" => spoof(),
        "slaac" => slaac(),
        "rogue" => rogue(),
        _ => return err("unknown_op", name),
    };
    for (step, w) in story.steps.iter_mut().zip(words[name]["steps"].as_array().unwrap()) {
        for (k, v) in w.as_object().unwrap() {
            step[k] = v.clone();
        }
    }
    let a = if six { A6 } else { A4 };
    let node = |id: &str, address: &str| {
        let bad = id == "second" && matches!(name, "spoof" | "rogue");
        json!({"id": id, "address": address, "bad": bad, "name": text(lang, &["journeys", "nodes", if bad { "attacker" } else { id }])})
    };
    let fresh = matches!(name, "dhcp" | "slaac");
    let mut nodes = vec![node("pc", if fresh { "" } else { a[0] }), node("second", if name == "rogue" { "fe80::20" } else { a[1] }), node("switch", ""),
                         node("r1", a[2]), node("r2", if six { ISP6 } else { ISP4 }), node("server", a[3])];
    if fresh || matches!(name, "arp" | "ndp") {
        nodes.truncate(4);
    }
    Ok(json!({"id": name, "family": if six { 6 } else { 4 }, "title": words[name]["title"], "summary": words[name]["summary"], "nodes": nodes,
              "mtu": if matches!(name, "mtu" | "pmtu") { json!(MTU) } else { Value::Null }, "steps": story.steps,
              "fields": section(lang, "journeys")["fields"]}))
}

/// The story as text, for terminals.
pub fn tell(v: &Value, deep: bool) -> String {
    let get = |v: &Value, k: &str| crate::content::plain(v[k].as_str().unwrap_or(""));
    let mut out = vec![format!("{}\n{}", get(v, "title"), get(v, "summary"))];
    for (i, s) in v["steps"].as_array().unwrap().iter().enumerate() {
        let mut lines = vec![format!("{}. {}", i + 1, get(s, "title"))];
        let route: Vec<String> = s["paths"].as_array().unwrap().iter()
            .map(|p| p.as_array().unwrap().iter().filter_map(Value::as_str).collect::<Vec<_>>().join(" > ")).collect();
        if !route.is_empty() {
            lines.push(format!("   [{}]{}", route.join(", "), if s["dropped"] == true { " x" } else { "" }));
        }
        let f = |part: &str, key: &str| s["packet"][part].as_array().into_iter().flatten().find(|f| f["key"] == key)
            .and_then(|f| f["value"].as_str()).unwrap_or("").to_string();
        if !s["packet"].is_null() {
            lines.push(fill("   {a} > {b}", &[("a", f("ether", "mac_src")), ("b", f("ether", "mac_dst"))]));
            if !f("ip", "src").is_empty() {
                let hops = if v["family"] == 6 { format!("hop limit {}", f("ip", "hop")) } else { format!("TTL {}", f("ip", "ttl")) };
                lines.push(format!("   {} > {}, {hops}, {} bytes", f("ip", "src"), f("ip", "dst"), s["packet"]["size"]));
            }
            lines.push(format!("   {}", s["packet"]["content"].as_str().unwrap()));
        }
        lines.push(format!("   {}", get(s, "simple")));
        if deep {
            lines.push(format!("   {}", get(s, "deep")));
        }
        out.push(lines.join("\n"));
    }
    out.join("\n\n")
}
