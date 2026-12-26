# subnetz

**Learn IPv4 and IPv6 addressing by moving the bits yourself.**

An address is drawn as four network connectors with eight contacts each. Press a contact to turn a bit over,
drag the border to change the prefix, and watch the network, the hosts and the broadcast address follow.
Switch to IPv6 and the board shows 128 bits in two rows: the prefix above, the interface identifier below.

![The workbench](https://raw.githubusercontent.com/bayramkotan/subnetz/main/docs/workbench.png)

![IPv6](https://raw.githubusercontent.com/bayramkotan/subnetz/main/docs/ipv6.png)

## Install

| Command | What you get |
|---|---|
| `pip install subnetz` or `pipx install subnetz` | Desktop app and command line |
| `npm install -g subnetz` | Command line, plus a library for Node and the browser |
| `cargo install subnetz` | Command line, plus a Rust library |

Portable builds for Windows, macOS and Linux are attached to every
[release](https://github.com/bayramkotan/subnetz/releases). Then run `subnetz`.

## What is inside

- **Workbench**: every fact about an address, where it sits in its block, and how the network was found, step by step.
- **Lessons**: 22 lessons in 80 steps. IPv4 goes from a single bit to longest prefix match; IPv6 from spelling an
  address to SLAAC, Neighbour Discovery, NAT64 and security. Each step has a simple and an in-depth explanation, and
  many have a small task on the board.
- **Divide**: cut a network in half with a click, into equal parts, or by host count (VLSM), and join the halves again.
- **Practice**: 21 kinds of questions without end, three levels, and a worked solution for every answer.
- **Concepts**: 72 concepts from ARP to 464XLAT, each with its RFC. Every underlined term opens its card.

English and Turkish, six themes, adjustable text size, full keyboard use. Nothing is sent anywhere; the app goes
online only when you ask it to check for updates.

![A lesson](https://raw.githubusercontent.com/bayramkotan/subnetz/main/docs/lesson.png)

## Command line

The same commands work in all three packages:

```
subnetz 192.168.10.77/26
subnetz split 10.0.0.0/24 --to 26
subnetz vlsm 10.0.0.0/24 office=100 lab=50 link=2
subnetz sum 10.1.4.0/24 10.1.5.0/24
subnetz same 10.0.0.5/24 10.0.1.5
subnetz route 10.1.5.20 0.0.0.0/0 10.1.0.0/16 10.1.5.0/24
subnetz learn mask
subnetz explain cidr
subnetz 2001:db8:a:1::25/64
subnetz split 2001:db8:a::/48 --to 56
subnetz eui64 00:1a:2b:3c:4d:5e 2001:db8:a:1::/64
subnetz quiz --kind network --level 2
```

Add `--json` for machine-readable output and `--lang tr` for Turkish.

## Library

One Rust engine does all the work. It takes a JSON request and returns a JSON answer.

```js
import { ask } from "subnetz";
ask("inspect", { net: "192.168.10.77/26" }).network;   // "192.168.10.64"
```

```rust
let answer = subnetz::call(r#"{"op":"inspect","net":"192.168.10.77/26"}"#);
```

```python
from subnetz.engine import ask
ask("inspect", net="192.168.10.77/26")["network"]
```

IPv6 numbers do not fit into JavaScript numbers, so sizes come as decimal text and addresses as 32 hexadecimal digits.

Operations: `inspect`, `split`, `vlsm`, `summarize`, `same`, `route`, `eui64`, `quiz`, `check`, `lessons`, `concepts`, `cli`.

## Türkçe

subnetz, IPv4 ve IPv6 adreslerini bitleri kendin oynatarak öğreten bir masaüstü uygulamasıdır. 22 ders,
sınırsız alıştırma, ağ bölme ve VLSM tezgâhı, 72 kavram içerir. Arayüz ve dersler Türkçe ve İngilizcedir.

## Development

```
pip install maturin pytest
maturin develop && python -m pytest -q
cargo test
npm run build && npm test
```

Fonts: Atkinson Hyperlegible Next and Mono (SIL Open Font License), made to keep 0 and O, 1 and l apart.

MIT © Bayram Kotan
