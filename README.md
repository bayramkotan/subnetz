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
- **Lessons**: 28 lessons in 98 steps. IPv4 goes from a single bit to fragments and ARP spoofing; IPv6 from spelling an
  address to SLAAC, Neighbour Discovery, path MTU, multicast and security. Each step has a simple and an in-depth explanation, and
  many have a small task on the board.
- **Journey**: follow a packet through a small network, step by step. Twelve journeys in 75 steps: DHCP and SLAAC, ARP and
  Neighbour Discovery, the way to the internet with and without NAT, traceroute, packets that are too large, ARP spoofing
  and forged router advertisements. Every frame and header is shown bit by bit, with real checksums; what a router
  changed is marked, and each field explains itself when pressed.
- **Routes**: write a routing table, choose a destination and see bit by bit which route wins.
- **Divide**: cut a network in half with a click, into equal parts, or by host count (VLSM), and join the halves again. Save the plan as PDF or CSV.
- **Practice**: 21 kinds of questions without end, three levels, and a worked solution for every answer.
- **Concepts**: 82 concepts from ARP to 464XLAT, each with its RFC. Every underlined term opens its card.

Twelve themes, six of them warm, adjustable text size, full keyboard use. Nothing is sent anywhere; the app goes
online only when you ask it to check for updates.

![Themes](https://raw.githubusercontent.com/bayramkotan/subnetz/main/docs/themes.png)

## Languages

Twenty interface languages: Azerbaijani, Indonesian, German, English, Spanish, French, Italian, Dutch, Polish, Portuguese,
Romanian, Turkish, Russian, Ukrainian, Arabic, Urdu, Persian, Chinese, Japanese and Korean. Arabic, Urdu and Persian run
from right to left, while addresses and formulas keep their order.

Menus, pages, address facts, practice questions with their solutions and error messages are in all twenty. Lessons,
journeys and concept cards are in English and Turkish so far; the other languages show them in English. Corrections are welcome: the
texts are in `src/subnetz/i18n/` and `content/`.

![A journey](https://raw.githubusercontent.com/bayramkotan/subnetz/main/docs/journey.png)

![Routes](https://raw.githubusercontent.com/bayramkotan/subnetz/main/docs/routes.png)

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
subnetz journey web
subnetz learn mask
subnetz explain cidr
subnetz 2001:db8:a:1::25/64
subnetz split 2001:db8:a::/48 --to 56
subnetz eui64 00:1a:2b:3c:4d:5e 2001:db8:a:1::/64
subnetz quiz --kind network --level 2
```

Add `--json` for machine-readable output and `--lang de` (or any of the twenty language codes) for another language.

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

Operations: `inspect`, `split`, `vlsm`, `summarize`, `same`, `route`, `journey`, `eui64`, `quiz`, `check`, `lessons`, `concepts`, `cli`.

## Türkçe

subnetz, IPv4 ve IPv6 adreslerini bitleri kendin oynatarak öğreten bir masaüstü uygulamasıdır. 28 ders,
12 paket yolculuğu, rota tablosu, sınırsız alıştırma, ağ bölme ve VLSM tezgâhı, 82 kavram içerir. Arayüz 20 dildedir;
dersler, yolculuklar ve kavramlar şimdilik Türkçe ve İngilizcedir. 12 tema vardır, altısı sıcak renklidir.

## Development

```
pip install maturin pytest
maturin develop && python -m pytest -q
cargo test
npm run build && npm test
```

Fonts: Atkinson Hyperlegible Next and Mono (SIL Open Font License), made to keep 0 and O, 1 and l apart;
Noto Sans for Cyrillic and Azerbaijani, Vazirmatn for Arabic, Persian and Urdu (both SIL Open Font License).

MIT © Bayram Kotan
