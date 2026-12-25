"""Interface texts: key -> (English, Turkish)."""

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
    "address_name": ("IPv4 address and prefix", "IPv4 adresi ve önek"),
    "row_addr": ("Address", "Adres"), "row_mask": ("Mask", "Maske"), "row_network": ("Network", "Ağ"),
    "net_bits": ("{n} network bits", "{n} ağ biti"), "host_bits": ("{n} host bits", "{n} host biti"),
    "bit_tip": ("Bit {i}, worth {w}", "{i}. bit, değeri {w}"), "bit_net": ("network", "ağ"), "bit_host": ("host", "host"),
    "board_name": ("Address board: 32 bits and the border at /{p}", "Adres tahtası: 32 bit, sınır /{p}"),
    "f_network": ("Network", "Ağ"), "f_first": ("First host", "İlk host"), "f_last": ("Last host", "Son host"),
    "f_broadcast": ("Broadcast", "Yayın"), "f_mask": ("Mask", "Maske"), "f_wildcard": ("Wildcard", "Wildcard"),
    "f_size": ("Addresses", "Adres sayısı"), "f_usable": ("Usable hosts", "Kullanılabilir host"),
    "f_scope": ("Kind", "Türü"), "f_role": ("This address is", "Bu adres"), "f_class": ("Old class", "Eski sınıfı"),
    "f_hex": ("Hexadecimal", "Onaltılık"), "f_ptr": ("Reverse DNS", "Ters DNS"),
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
    "about_text": ("Learn IPv4 addressing and subnetting by moving the bits yourself.",
                   "IPv4 adreslerini ve alt ağları bitleri kendin oynatarak öğren."),
    "install": ("Ways to install", "Kurulum yolları"),
    "ins_pip": ("Desktop app and command line", "Masaüstü uygulaması ve komut satırı"),
    "ins_npm": ("Command line, Node and browser library", "Komut satırı, Node ve tarayıcı kitaplığı"),
    "ins_cargo": ("Command line and Rust library", "Komut satırı ve Rust kitaplığı"),
    "portable": ("Portable builds for Windows, macOS and Linux", "Windows, macOS ve Linux için kurulumsuz sürümler"),
    "keys": ("Ctrl+1 … Ctrl+5\tPages\nCtrl+L\tType an address\nAlt+Right, Alt+Left\tNext and previous step\n"
             "Left, Right\tMove along the bits (board selected)\nSpace\tTurn the selected bit over\n"
             "+ and −\tMove the border\nCtrl+D\tIn-depth explanations\nCtrl++, Ctrl+−, Ctrl+0\tText size",
             "Ctrl+1 … Ctrl+5\tSayfalar\nCtrl+L\tAdres yaz\nAlt+Sağ, Alt+Sol\tSonraki ve önceki adım\n"
             "Sol, Sağ\tBitler arasında gez (tahta seçiliyken)\nBoşluk\tSeçili biti çevir\n"
             "+ ve −\tSınırı kaydır\nCtrl+D\tDerin açıklamalar\nCtrl++, Ctrl+−, Ctrl+0\tYazı boyu"),
    "t_cat6": ("Cat 6", "Cat 6"), "t_rack": ("Server room", "Sistem odası"), "t_fiber": ("Fibre", "Fiber"),
    "t_blueprint": ("Blueprint", "Ozalit"), "t_copper": ("Copper", "Bakır"), "t_contrast": ("High contrast", "Yüksek karşıtlık"),
}

LANG = "en"


def tr(key, **values):
    text = TEXTS[key][1 if LANG == "tr" else 0]
    for k, v in values.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def number(n):
    return f"{n:,}".replace(",", "." if LANG == "tr" else ",")
