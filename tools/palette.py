"""The colour workshop. Themes are written here as lightness, chroma and hue (OKLCH), which match what the eye sees:
the same lightness step looks the same in every hue. Text colours are moved along the lightness axis until they
are readable on every surface they appear on. Prints the THEMES table for src/subnetz/theme.py."""
import math

FRAME = ("frame", "frame2", "jack", "slot", "f_ink", "f_muted", "f_net", "f_host", "f_green", "f_bad")
PAGE = ("bench", "plate", "sheet", "ink", "muted", "rule", "net", "host", "green", "brown", "bad", "on")


def rgb(L, C, H):
    """OKLCH to linear sRGB."""
    a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    l, m, s = (L + .3963377774 * a + .2158037573 * b) ** 3, (L - .1055613458 * a - .0638541728 * b) ** 3, (L - .0894841775 * a - 1.291485548 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
            -.0041960863 * l - .7034186147 * m + 1.707614701 * s)


def hexa(L, C, H):
    """The nearest colour a screen can show: chroma gives way, lightness and hue stay."""
    while C > 0 and not all(-1e-4 <= x <= 1.0001 for x in rgb(L, C, H)):
        C -= .002
    out = []
    for x in rgb(L, max(C, 0), H):
        x = min(1, max(0, x))
        out.append(round(255 * (12.92 * x if x <= .0031308 else 1.055 * x ** (1 / 2.4) - .055)))
    return "#%02X%02X%02X" % tuple(out)


def linear(h):
    return [(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))]


def light(h):
    r, g, b = linear(h)
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    x, y = sorted((light(a), light(b)), reverse=True)
    return (x + .05) / (y + .05)


def readable(lch, backs, least):
    """Move away from the backgrounds in small steps until the contrast is enough."""
    L, C, H = lch
    step = .004 if light(hexa(L, C, H)) > max(light(b) for b in backs) else -.004
    while min(contrast(hexa(L, C, H), b) for b in backs) < least and 0 < L < 1:
        L += step
    return hexa(min(1, max(0, L)), C, H)


def build(spec):
    c = {k: hexa(*spec[k]) for k in ("frame", "frame2", "jack", "slot", "bench", "plate", "sheet", "rule", "on")}
    frame, page = [c["frame"], c["frame2"], c["jack"], c["slot"]], [c["bench"], c["plate"], c["sheet"]]
    for k in ("f_ink", "f_muted", "f_net", "f_host", "f_green", "f_bad"):
        wire = k in ("f_net", "f_host")      # text on the frame, but only a drawn shape in the slot
        c[k] = readable(spec[k], frame[:3] if wire else frame, 7 if k == "f_ink" else 4.6)
        assert contrast(c[k], c["slot"]) >= 3, k
    for k in ("ink", "muted", "net", "host", "green", "brown", "bad"):
        c[k] = readable(spec[k], page + ([c["on"]] if k in ("net", "host", "green") else []), 9 if k == "ink" else 4.6)
    return c


def dark_frame(h, L=.27, C=.035, h2=None, C2=None, L2=None):
    h2, C2, L2 = h if h2 is None else h2, C if C2 is None else C2, L - .03 if L2 is None else L2
    return dict(frame=(L, C, h), frame2=(L2, C2, h2), jack=(L + .075, C * 1.1, h), slot=(L - .085, C * .8, h),
                f_ink=(.97, .012, 80), f_muted=(.80, .03, h), f_green=(.86, .13, 135), f_bad=(.82, .10, 25))


def light_frame(h, L=.90, C=.05, h2=None, C2=None):
    return dict(frame=(L, C, h), frame2=(L - .015, C if C2 is None else C2, h if h2 is None else h2), jack=(L + .06, C * .45, h),
                slot=(L - .055, C * 1.1, h), f_ink=(.28, .045, h), f_muted=(.47, .05, h), f_green=(.45, .10, 145), f_bad=(.48, .17, 27))


def light_page(h, C=.006, ink=.27, ink_c=.03):
    return dict(bench=(.988, C, h), plate=(.958, C * 2.2, h), sheet=(1, 0, h), ink=(ink, ink_c, h), muted=(.50, .03, h), rule=(.895, C * 3, h),
                green=(.47, .10, 148), brown=(.50, .06, h), bad=(.50, .18, 27), on=(1, 0, 0))


def dark_page(h, L=.25, C=.014):
    return dict(bench=(L, C, h), plate=(L + .045, C * 1.15, h), sheet=(L + .075, C * 1.2, h), ink=(.95, .012, 80), muted=(.78, .02, h),
                rule=(L + .15, C * 1.4, h), green=(.84, .12, 140), brown=(.80, .05, h), bad=(.80, .11, 25), on=(L - .06, C, h))


SPECS = {
    # the sky a quarter of an hour after the sun: violet above, rose at the horizon
    "sunset": {**dark_frame(305, .29, .075, 5, .105, .36), **light_page(30, .008, ink_c=.05), "f_net": (.80, .145, 58), "f_host": (.82, .10, 340),
               "net": (.56, .17, 40), "host": (.50, .15, 330)},
    # madder red and indigo on undyed wool: the two dyes of an Anatolian kilim
    "kilim": {**light_frame(66, .895, .034, 42, .052), **light_page(60, .006), "f_net": (.56, .19, 28), "f_host": (.42, .12, 268),
              "net": (.54, .19, 28), "host": (.44, .13, 268)},
    # daylight through honey: the only warm theme with a bright frame
    "amber": {**light_frame(84, .915, .085, 66, .085), **light_page(85, .008), "f_net": (.60, .17, 45), "f_host": (.47, .08, 215),
              "net": (.57, .16, 45), "host": (.46, .08, 215)},
    # seeds, rind and leaf
    "pomegranate": {**dark_frame(8, .285, .085, 350, .075), **light_page(15, .007, ink_c=.045), "f_net": (.75, .16, 15), "f_host": (.87, .115, 88),
                    "net": (.43, .17, 12), "host": (.56, .125, 84)},
    # oiled wood, lamp light, sage
    "walnut": {**dark_frame(48, .25, .030), **dark_page(52, .29, .024), "f_net": (.80, .125, 68), "f_host": (.82, .06, 170),
               "net": (.80, .125, 68), "host": (.83, .06, 170)},
    # charcoal with a glow in it
    "ember": {**dark_frame(30, .185, .010, 28, .045, .22), **dark_page(35, .205, .010), "f_net": (.71, .19, 38), "f_host": (.87, .13, 88),
              "net": (.73, .175, 40), "host": (.87, .125, 88)},
    "cat6": {**dark_frame(252, .29, .058, 262), **light_page(250, .004), "f_net": (.78, .145, 55), "f_host": (.81, .09, 240),
             "net": (.55, .155, 45), "host": (.50, .13, 252)},
    "rack": {**dark_frame(240, .215, .016), **dark_page(240, .25, .014), "f_net": (.79, .135, 60), "f_host": (.80, .09, 235),
             "net": (.79, .135, 60), "host": (.81, .085, 235)},
    "fiber": {**light_frame(195, .905, .042, 175, .045), **light_page(190, .004), "f_net": (.57, .19, 32), "f_host": (.44, .08, 205),
              "net": (.57, .19, 32), "host": (.46, .085, 205)},
    "blueprint": {**dark_frame(262, .32, .105, 264), **dark_page(262, .37, .105), "f_net": (.88, .12, 92), "f_host": (.86, .065, 235),
                  "net": (.89, .115, 92), "host": (.88, .06, 235)},
    # copper roofs and the green they turn into
    "copper": {**dark_frame(180, .285, .036, 195), **light_page(165, .005), "f_net": (.77, .125, 48), "f_host": (.86, .075, 175),
               "net": (.56, .135, 45), "host": (.41, .065, 185)},
}

if __name__ == "__main__":
    for name, spec in SPECS.items():
        c = build(spec)
        print(f'    "{name}": _theme("{" ".join(c[k] for k in FRAME)}",\n{" " * (len(name) + 15)}"{" ".join(c[k] for k in PAGE)}"),')
