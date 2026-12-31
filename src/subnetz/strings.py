"""Interface texts: key -> (English, Turkish). The other languages are in `i18n/`, one file each."""
import json
import re
from functools import lru_cache
from importlib import resources

# in the order of their own names, the way the menu shows them
LANGUAGES = {
    "az": "Azərbaycan Türkcəsi", "id": "Bahasa Indonesia", "de": "Deutsch", "en": "English", "es": "Español", "fr": "Français",
    "it": "Italiano", "nl": "Nederlands", "pl": "Polski", "pt": "Português", "ro": "Română", "tr": "Türkçe", "ru": "Русский",
    "uk": "Українська", "ar": "العربية", "ur": "اردو", "fa": "فارسی", "zh": "中文", "ja": "日本語", "ko": "한국어"}
RIGHT_TO_LEFT = {"ar", "fa", "ur"}
WITH_LESSONS = {"en", "tr"}      # the others show the lessons and concepts in English for now

TEXTS = {
    "bench": ("Workbench", "Tezgâh"), "lessons": ("Lessons", "Dersler"), "divide": ("Divide", "Böl"),
    "practice": ("Practice", "Alıştırma"), "concepts": ("Concepts", "Kavramlar"),
    "file": ("&File", "&Dosya"), "view": ("&View", "&Görünüm"), "go": ("&Go", "G&it"), "help": ("&Help", "&Yardım"),
    "copy_address": ("Copy address", "Adresi kopyala"), "copy_summary": ("Copy summary", "Özeti kopyala"),
    "save_board": ("Save board as image…", "Tahtayı resim olarak kaydet…"), "settings": ("Settings…", "Ayarlar…"),
    "quit": ("Quit", "Çık"), "theme": ("Theme", "Tema"), "language": ("Language", "Dil"),
    "larger": ("Larger text", "Yazıyı büyüt"), "smaller": ("Smaller text", "Yazıyı küçült"),
    "normal": ("Normal text size", "Normal yazı boyu"), "deep": ("In-depth explanations", "Derin açıklamalar"),
    "fullscreen": ("Full screen", "Tam ekran"), "next_step": ("Next step", "Sonraki adım"),
    "prev_step": ("Previous step", "Önceki adım"), "shortcuts": ("Keyboard shortcuts", "Klavye kısayolları"),
    "updates": ("Check for updates…", "Güncellemeleri denetle…"), "about": ("About subnetz", "subnetz hakkında"),
    "address_name": ("Address and prefix", "Adres ve önek"),
    "row_addr": ("Address", "Adres"), "row_mask": ("Mask", "Maske"), "row_network": ("Network", "Ağ"),
    "row_prefix": ("Prefix", "Önek"), "row_iid": ("Interface", "Arayüz"),
    "net_bits": ("{n} network bits", "{n} ağ biti"), "host_bits": ("{n} host bits", "{n} host biti"),
    "iid_bits": ("{n} bits left", "{n} bit kaldı"), "iid_bits64": ("{n} interface bits", "{n} arayüz biti"),
    "bit_iid": ("right of the border", "sınırın sağı"),
    "bit_tip": ("Bit {i}, worth {w}", "{i}. bit, değeri {w}"), "bit_net": ("network", "ağ"), "bit_host": ("host", "host"),
    "board_name": ("Address board: {n} bits and the border at /{p}", "Adres tahtası: {n} bit, sınır /{p}"),
    "f_network": ("Network", "Ağ"), "f_first": ("First host", "İlk host"), "f_last": ("Last host", "Son host"),
    "f_broadcast": ("Broadcast", "Yayın"), "f_mask": ("Mask", "Maske"), "f_wildcard": ("Wildcard", "Wildcard"),
    "f_size": ("Addresses", "Adres sayısı"), "f_usable": ("Usable hosts", "Kullanılabilir host"),
    "f_scope": ("Kind", "Türü"), "f_role": ("This address is", "Bu adres"), "f_class": ("Old class", "Eski sınıfı"),
    "f_hex": ("Hexadecimal", "Onaltılık"), "f_ptr": ("Reverse DNS", "Ters DNS"),
    "f_full": ("In full", "Uzun yazılış"), "f_last6": ("Last address", "Son adres"), "f_first6": ("First address", "İlk adres"),
    "f_nets64": ("/64 networks inside", "İçindeki /64 ağlar"), "f_solicited": ("Listens on", "Dinlediği grup"),
    "f_mac": ("Hardware address", "Donanım adresi"), "f_inner": ("IPv4 inside", "İçindeki IPv4"),
    "lead_host": ("{a} is a host in the network {c}.", "{a}, {c} ağında bir host."),
    "lead_network": ("{a} is the name of the network {c}.", "{a}, {c} ağının kendi adı."),
    "lead_broadcast": ("{a} reaches everybody in {c}.", "{a}, {c} ağındaki herkese ulaşır."),
    "lead_p2p": ("{a} is one end of the link {c}.", "{a}, {c} bağlantısının bir ucu."),
    "lead_single": ("{c} is a single address.", "{c} tek bir adres."),
    "lead_interface": ("{a} is an address in the network {c}.", "{a}, {c} ağında bir adres."),
    "lead_router-anycast": ("{a} is the name of the network {c}.", "{a}, {c} ağının kendi adı."),
    "lead_group": ("{a} is the address of a group.", "{a}, bir grubun adresi."),
    "where": ("Where it sits in the block", "Bloğun neresinde"),
    "how": ("How the network is found", "Ağ nasıl bulundu"),
    "how_1": ("The border falls in octet {octet}. The mask there is {m}.",
              "Sınır {octet}. oktete düşüyor. Maske orada {m}."),
    "how_2": ("[[block-size|Block size]]: 256 − {m} = {step}.", "[[block-size|Blok boyu]]: 256 − {m} = {step}."),
    "how_3": ("{v} lies between {a} and {b}, so the block starts at {a}.",
              "{v}, {a} ile {b} arasında; blok {a} değerinde başlar."),
    "how_4": ("[[network-address|Network]] {net}, [[broadcast|broadcast]] {bc}.",
              "[[network-address|Ağ]] {net}, [[broadcast|yayın]] {bc}."),
    "how_0": ("/0 has no network bits: every IPv4 address is in this block.",
              "/0’da ağ biti yok: bütün IPv4 adresleri bu blokta."),
    "how_31": ("A [[p2p31|/31]] has no broadcast: both addresses are usable.",
               "[[p2p31|/31]] ağda yayın yoktur: iki adres de kullanılır."),
    "how_32": ("A /32 is one single address.", "/32 tek bir adrestir."),
    "how6_a": ("One hexadecimal digit is 4 bits. /{p} covers exactly {d} digits.",
               "Bir onaltılık basamak 4 bittir. /{p} tam {d} basamak kaplar."),
    "how6_b": ("One hexadecimal digit is 4 bits. /{p} covers {d} digits and {r} bits of the next one.",
               "Bir onaltılık basamak 4 bittir. /{p}, {d} basamak ve sonrakinin {r} bitini kaplar."),
    "how6_c": ("Keep those and write 0 for the rest: [[network-address|network]] {net}.",
               "Onları koru, gerisine 0 yaz: [[network-address|ağ]] {net}."),
    "how6_d": ("64 − {p} = {k} bits number the networks: room for {n} [[net64|/64 networks]].",
               "64 − {p} = {k} bit ağları numaralar: {n} tane [[net64|/64]] sığar."),
    "how6_e": ("The other 64 bits are the [[interface-id|interface identifier]].",
               "Öteki 64 bit [[interface-id|arayüz kimliğidir]]."),
    "how6_f": ("Longer than /64: devices cannot [[slaac|make their own address]] here.",
               "/64’ten uzun: cihazlar burada [[slaac|kendi adresini yapamaz]]."),
    "how6_g": ("It was made from the hardware address {mac} with [[eui64|EUI-64]].",
               "Donanım adresi {mac} kullanılarak [[eui64|EUI-64]] ile yapılmış."),
    "how6_127": ("/127 is for a link between two routers: both addresses are usable.",
                 "/127, iki yönlendirici arasındaki hat içindir: iki adres de kullanılır."),
    "how6_128": ("/128 is one single address.", "/128 tek bir adrestir."),
    "equal": ("Equal parts", "Eşit parçalar"),
    "sizes6": ("Common sizes", "Yaygın boylar"),
    "sizes6_text": ("**/48**  a site\n65,536 [[net64|/64 networks]]\n\n**/56**  a home or small office\n256 networks\n\n"
                    "**/60**  a home\n16 networks\n\nCut at every 4th bit, and the border falls between two digits.",
                    "**/48**  bir site\n65.536 [[net64|/64 ağ]]\n\n**/56**  ev ya da küçük ofis\n256 ağ\n\n"
                    "**/60**  ev\n16 ağ\n\nHer 4 bitte bir kesersen sınır iki basamağın arasına düşer."),
    "progress": ("{n} of {all} steps", "{all} adımdan {n} tanesi"), "motion": ("Animate the board", "Tahta hareketli olsun"),
    "switch": ("Switch IPv4 / IPv6", "IPv4 / IPv6 değiştir"),
    "step_of": ("Step {i} of {n}", "Adım {i} / {n}"), "back": ("Back", "Geri"), "next": ("Next", "İleri"),
    "next_lesson": ("Next lesson", "Sonraki ders"), "try": ("Try it", "Dene"), "done": ("Done", "Oldu"),
    "reset_board": ("Reset board", "Tahtayı sıfırla"),
    "simple": ("Simple", "Basit"), "in_depth": ("In depth", "Derin"),
    "block": ("Block", "Blok"), "start": ("Start", "Başla"),
    "divide_hint": ("Click a block to cut it in half. Right-click to join it with its other half.",
                    "İkiye bölmek için bloğa tıkla. Öteki yarısıyla birleştirmek için sağ tıkla."),
    "needs": ("Fit networks by size", "Ağları boylarına göre yerleştir"),
    "needs_hint": ("One per line: name and number of hosts", "Her satıra bir ağ: ad ve host sayısı"),
    "needs_sample": ("office 100\nlab 50\nlink 2", "ofis 100\nlaboratuvar 50\nhat 2"),
    "fit": ("Fit", "Yerleştir"), "free": ("free", "boş"), "hosts": ("Hosts", "Host"), "name": ("Name", "Ad"),
    "need_line": ("Line {n}: write a name and a number, for example “office 100”.",
                  "{n}. satır: bir ad ve bir sayı yaz, örneğin “ofis 100”."),
    "too_small": ("This block is a single address and cannot be cut.", "Bu blok tek adres, bölünemez."),
    "too_many": ("That is enough pieces for one screen. Join some first.",
                 "Bir ekran için bu kadar parça yeter. Önce birkaçını birleştir."),
    "no_buddy": ("Its other half is cut further. Join those pieces first.",
                 "Öteki yarısı daha da bölünmüş. Önce o parçaları birleştir."),
    "mixed": ("Mixed", "Karışık"), "level": ("Level", "Düzey"), "level_1": ("Easy", "Kolay"),
    "level_2": ("Medium", "Orta"), "level_3": ("Hard", "Zor"),
    "check": ("Check", "Denetle"), "hint": ("Hint", "İpucu"), "new_q": ("Next question", "Sonraki soru"),
    "your_answer": ("Your answer", "Yanıtın"), "right": ("Correct", "Doğru"),
    "wrong": ("The answer is {a}", "Doğru yanıt: {a}"),
    "score": ("{r} of {n} correct, {s} in a row", "{n} soruda {r} doğru, art arda {s}"),
    "search": ("Search concepts", "Kavram ara"), "nothing": ("No concept matches “{q}”.", "“{q}” ile eşleşen kavram yok."),
    "open_concept": ("Open in Concepts", "Kavramlarda aç"), "text_size": ("Text size", "Yazı boyu"),
    "level_text": ("Explanations", "Açıklamalar"), "clear": ("Clear progress and scores", "İlerlemeyi ve puanları sil"),
    "cleared": ("Progress cleared", "İlerleme silindi"), "close": ("Close", "Kapat"), "copied": ("Copied", "Kopyalandı"),
    "saved": ("Saved: {x}", "Kaydedildi: {x}"), "save_failed": ("Could not save to {x}", "{x} konumuna kaydedilemedi"),
    "latest": ("You have the latest version, {v}.", "En son sürümü kullanıyorsun: {v}."),
    "newer": ("Version {v} is available. You have {mine}.", "{v} sürümü çıktı. Sendeki {mine}."),
    "offline": ("Could not reach PyPI. Check the connection and try again.",
                "PyPI’a ulaşılamadı. Bağlantıyı denetleyip yeniden dene."),
    "checking": ("Checking…", "Denetleniyor…"),
    "about_text": ("Learn IPv4 and IPv6 addressing by moving the bits yourself.",
                   "IPv4 ve IPv6 adreslerini bitleri kendin oynatarak öğren."),
    "install": ("Ways to install", "Kurulum yolları"),
    "ins_pip": ("Desktop app and command line", "Masaüstü uygulaması ve komut satırı"),
    "ins_npm": ("Command line, Node and browser library", "Komut satırı, Node ve tarayıcı kitaplığı"),
    "ins_cargo": ("Command line and Rust library", "Komut satırı ve Rust kitaplığı"),
    "portable": ("Portable builds for Windows, macOS and Linux", "Windows, macOS ve Linux için kurulumsuz sürümler"),
    "keys": ("Ctrl+1 … Ctrl+7\tPages\nCtrl+I\tSwitch IPv4 / IPv6\nCtrl+L\tType an address\nAlt+Right, Alt+Left\tNext and previous step\n"
             "Left, Right\tMove along the bits (board selected)\nSpace\tTurn the selected bit over\n"
             "+ and −\tMove the border\nCtrl+D\tIn-depth explanations\nCtrl++, Ctrl+−, Ctrl+0\tText size",
             "Ctrl+1 … Ctrl+7\tSayfalar\nCtrl+I\tIPv4 / IPv6 değiştir\nCtrl+L\tAdres yaz\nAlt+Sağ, Alt+Sol\tSonraki ve önceki adım\n"
             "Sol, Sağ\tBitler arasında gez (tahta seçiliyken)\nBoşluk\tSeçili biti çevir\n"
             "+ ve −\tSınırı kaydır\nCtrl+D\tDerin açıklamalar\nCtrl++, Ctrl+−, Ctrl+0\tYazı boyu"),
    "journey": ("Journey", "Yolculuk"),
    "routes": ("Routes", "Rotalar"),
    "play": ("Play", "Oynat"),
    "pause": ("Pause", "Durdur"),
    "again": ("From the start", "Baştan"),
    "header_hint": ("Press a field to see what it does.", "Ne işe yaradığını görmek için bir alana bas."),
    "changed": ("Changed at this step", "Bu adımda değişti"),
    "watch": ("Watch it as a journey", "Yolculuk olarak izle"),
    "t_neigh4": ("ARP table", "ARP tablosu"),
    "t_neigh6": ("Neighbour table", "Komşu tablosu"),
    "t_nat": ("NAT table", "NAT tablosu"),
    "t_config": ("Known now", "Artık bilinen"),
    "r_dest": ("Destination", "Hedef"),
    "r_table": ("Routing table", "Yönlendirme tablosu"),
    "r_hint": ("One route per line: network, then next hop", "Her satıra bir rota: ağ, sonra sonraki durak"),
    "r_best": ("Route {net} wins: /{p} is the longest match. Next hop: {via}", "{net} rotası kazandı: en uzun eşleşme /{p}. Sonraki durak: {via}"),
    "r_none": ("No route fits. The packet is dropped.", "Hiçbir rota uymuyor. Paket atılır."),
    "r_hit": ("all {n} bits fit", "{n} bitin hepsi uyuyor"),
    "r_miss": ("bit {i} is different", "{i}. bit farklı"),
    "r_another": ("Another destination", "Başka bir hedef"),
    "export": ("Save the plan…", "Planı kaydet…"),
    "saved_as": ("PDF document (*.pdf);;CSV table (*.csv)", "PDF belgesi (*.pdf);;CSV tablosu (*.csv)"),
    "untranslated": ("The lesson and concept texts are not translated yet and are shown in English.",
                     "Ders ve kavram metinleri henüz çevrilmedi, İngilizce gösteriliyor."),
    "t_kilim": ("Kilim", "Kilim"), "t_amber": ("Amber", "Kehribar"), "t_pomegranate": ("Pomegranate", "Nar"),
    "t_sunset": ("Sunset", "Günbatımı"), "t_walnut": ("Walnut", "Ceviz"), "t_ember": ("Ember", "Kor"),
    "t_cat6": ("Cat 6", "Cat 6"), "t_rack": ("Server room", "Sistem odası"), "t_fiber": ("Fibre", "Fiber"),
    "t_blueprint": ("Blueprint", "Ozalit"), "t_copper": ("Copper", "Bakır"), "t_contrast": ("High contrast", "Yüksek karşıtlık"),
}

LANG = "en"
THOUSANDS = {**dict.fromkeys(("tr", "az", "de", "es", "pt", "it", "nl", "id", "ro"), "."),
             **dict.fromkeys(("fr", "pl", "ru", "uk"), "\u00a0")}


@lru_cache
def table(lang):
    if lang in ("en", "tr"):
        return {k: v[lang == "tr"] for k, v in TEXTS.items()}
    return json.loads(resources.files("subnetz").joinpath("i18n", f"{lang}.json").read_text(encoding="utf-8"))


def rtl():
    return LANG in RIGHT_TO_LEFT


# markup | an address, a number, a formula or an English name
PIECE = re.compile(r"(\[\[[\w-]+\||<[^>]*>|\u2066[^\u2069]*\u2069)|(`[^`]+`(?:/\d+)?|(?:[A-Za-z0-9]|:(?=[:0-9a-f])|/(?=\d))"
                   r"(?:[ ,.:/=+×−–…<>%_^\-]*[A-Za-z0-9])*(?:::|:(?=:))?)")


def ltr(text):
    """Keep addresses and formulas in one piece, read from the left, inside a right-to-left sentence."""
    if not rtl():
        return text
    text = PIECE.sub(lambda m: m[1] or f"\u2066{m[2]}\u2069", text)
    # the mark in front keeps a sentence that begins with an address from being laid out as English
    return "\u200f" + text if re.search("[\u0600-\u06ff]", text) and text[0] != "\u200f" else text


def bare(text):
    """Without the invisible direction marks, for text that is read again as input."""
    return re.sub("[\u200e\u200f\u2066-\u2069]", "", text)


def tr(key, **values):
    text = table(LANG)[key]
    for k, v in values.items():
        text = text.replace("{" + k + "}", str(v))
    return ltr(text)


def number(n):
    return f"{int(n):,}".replace(",", THOUSANDS.get(LANG, ","))
