"""Build the utility stylesheet used by the supplied Stitch screens.

The screens use a small set of Tailwind style utilities. This local build
keeps the application independent of the browser CDN.
"""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
config = (root / "tailwind.config.cjs").read_text(encoding="utf-8")
colors = dict(re.findall(r"""["']?([a-z][a-z-]*)["']?:\s*["'](#[\da-fA-F]{6})""", config))
source = "\n".join(p.read_text(encoding="utf-8") for p in
                   (root / "app/templates").rglob("*.html"))
source += "\n" + "\n".join(p.read_text(encoding="utf-8") for p in
                           (root / "app/static/js").glob("*.js"))
tokens = set(re.findall(r"(?<![\w-])(?:[a-z][\w-]*:)*[a-z][\w-]*(?:\.\d+)?(?:/\d+)?", source))
tokens.update(["max-w-[85%]"])
spacing = {"0": "0", "px": "1px", "gutter-xs": "4px", "gutter-sm": "8px",
           "gutter-md": "16px", "gutter-lg": "24px", "gutter-xl": "32px",
           "page-margin": "20px", "nav-height": "72px", "section": "28px"}
spacing.update({str(n / 2).removesuffix(".0"): f"{n / 8:g}rem" for n in range(1, 101)})
sizes = {
    "display-lg": (36, 44, 700), "display-lg-mobile": (28, 34, 700),
    "headline-lg": (24, 30, 600), "headline-md": (20, 26, 600),
    "title-lg": (18, 24, 600), "title-md": (16, 22, 600),
    "body-lg": (15, 22, 400), "body-md": (14, 20, 400), "body-sm": (12, 16, 400),
    "label-lg": (14, 20, 500), "label-md": (12, 16, 500), "label-sm": (12, 14, 500),
    "mono-md": (13, 18, 500), "mono-sm": (12, 14, 500)
}
fixed = {
    "block": "display:block", "inline-block": "display:inline-block",
    "inline-flex": "display:inline-flex", "flex": "display:flex", "grid": "display:grid",
    "flex-col": "flex-direction:column", "flex-wrap": "flex-wrap:wrap", "flex-1": "flex:1 1 0%",
    "items-center": "align-items:center", "items-start": "align-items:flex-start",
    "items-end": "align-items:flex-end", "justify-between": "justify-content:space-between",
    "justify-center": "justify-content:center", "justify-end": "justify-content:flex-end",
    "justify-start": "justify-content:flex-start",
    "self-end": "align-self:flex-end", "self-start": "align-self:flex-start",
    "shrink-0": "flex-shrink:0", "fixed": "position:fixed", "relative": "position:relative",
    "absolute": "position:absolute", "sticky": "position:sticky",
    "inset-0": "inset:0", "top-0": "top:0", "bottom-0": "bottom:0", "left-0": "left:0",
    "right-0": "right:0", "overflow-hidden": "overflow:hidden", "overflow-x-auto": "overflow-x:auto",
    "border": "border-width:1px;border-style:solid", "border-b": "border-bottom:1px solid #dee4dc",
    "border-t": "border-top:1px solid #dee4dc", "rounded": "border-radius:12px",
    "rounded-md": "border-radius:12px", "rounded-lg": "border-radius:16px",
    "rounded-xl": "border-radius:20px", "rounded-2xl": "border-radius:24px",
    "rounded-full": "border-radius:9999px", "rounded-t-lg": "border-radius:16px 16px 0 0",
    "rounded-tl-sm": "border-top-left-radius:8px", "rounded-tr-sm": "border-top-right-radius:8px",
    "mx-auto": "margin-left:auto;margin-right:auto", "my-auto": "margin-top:auto;margin-bottom:auto",
    "min-w-0": "min-width:0", "max-w-md": "max-width:28rem", "max-w-prose": "max-width:65ch",
    "max-w-[85%]": "max-width:85%", "min-h-screen": "min-height:100vh",
    "text-center": "text-align:center", "text-left": "text-align:left",
    "text-balance": "text-wrap:balance", "text-pretty": "text-wrap:pretty",
    "truncate": "overflow:hidden;text-overflow:ellipsis;white-space:nowrap",
    "line-through": "text-decoration-line:line-through", "underline": "text-decoration-line:underline",
    "cursor-pointer": "cursor:pointer", "tabular-nums": "font-variant-numeric:tabular-nums",
    "antialiased": "-webkit-font-smoothing:antialiased",
    "font-body": 'font-family:"Poppins","Segoe UI",sans-serif', "font-label": 'font-family:"Poppins","Segoe UI",sans-serif',
    "font-headline": 'font-family:"Instrument Sans","Segoe UI",sans-serif',
    "font-display": 'font-family:"Instrument Sans","Segoe UI",sans-serif',
    "font-mono": 'font-family:"Source Code Pro",monospace', "font-medium": "font-weight:500",
    "shadow-sm": "box-shadow:0 2px 10px rgba(26,28,25,.04)",
    "shadow-lg": "box-shadow:0 10px 25px rgba(26,28,25,.12)",
    "transition-all": "transition:all .24s ease", "transition-colors": "transition:color .12s,background-color .12s,border-color .12s",
    "transition-opacity": "transition:opacity .12s", "duration-state-change": "transition-duration:120ms",
    "duration-surface-enter": "transition-duration:240ms"
}


def utility(name):
    if name in fixed:
        return fixed[name]
    if name.startswith("text-") and name[5:] in sizes:
        size, line, weight = sizes[name[5:]]
        return f"font-size:{size}px;line-height:{line}px;font-weight:{weight}"
    for prefix, prop in (("bg-", "background-color"), ("text-", "color"), ("border-", "border-color"), ("ring-", "--ring-color")):
        if name.startswith(prefix):
            color, _, opacity = name[len(prefix):].partition("/")
            if color in colors:
                value = colors[color]
                if opacity:
                    rgb = ",".join(str(int(value[i:i+2], 16)) for i in (1, 3, 5))
                    value = f"rgba({rgb},{int(opacity)/100:g})"
                return f"{prop}:{value}"
    match = re.fullmatch(r"(p[xybltr]?|m[xybltr]?|gap(?:-[xy])?|[wh]|min-h|top|left)-(.+)", name)
    if match and match[2] in spacing:
        key, value = match[1], spacing[match[2]]
        if key.startswith(("p", "m")) and key not in ("min-h",):
            prop = "padding" if key[0] == "p" else "margin"
            sides = {"": [""], "x": ["-left", "-right"], "y": ["-top", "-bottom"],
                     "b": ["-bottom"], "t": ["-top"], "l": ["-left"], "r": ["-right"]}[key[1:]]
            return ";".join(f"{prop}{side}:{value}" for side in sides)
        prop = {"w": "width", "h": "height", "min-h": "min-height", "top": "top", "left": "left",
                "gap": "gap", "gap-x": "column-gap", "gap-y": "row-gap"}[key]
        return f"{prop}:{value}"
    match = re.fullmatch(r"grid-cols-(\d+)", name)
    if match:
        return f"grid-template-columns:repeat({match[1]},minmax(0,1fr))"
    match = re.fullmatch(r"col-span-(\d+)", name)
    if match:
        return f"grid-column:span {match[1]} / span {match[1]}"
    if name in ("w-full", "h-full", "h-px", "w-px"):
        return {"w-full": "width:100%", "h-full": "height:100%", "h-px": "height:1px", "w-px": "width:1px"}[name]
    if re.fullmatch(r"z-\d+", name):
        return "z-index:" + name[2:]
    if re.fullmatch(r"opacity-\d+", name):
        return f"opacity:{int(name[8:])/100:g}"
    if name == "scale-95":
        return "transform:scale(.95)"
    if name == "ring-1":
        return "box-shadow:0 0 0 1px var(--ring-color,#365641)"
    return ""


def escape(value):
    return re.sub(r"([^\w-])", r"\\\1", value)


rules = []
for token in sorted(tokens, key=lambda x: (x.count(":"), len(x.split("-")[0]) > 1, x)):
    parts = token.split(":")
    name = parts[-1]
    declaration = utility(name)
    if not declaration:
        continue
    selector = "." + escape(token)
    media = False
    for variant in parts[:-1]:
        if variant in ("hover", "focus", "active"):
            selector += ":" + variant
        elif variant == "placeholder":
            selector += "::placeholder"
        elif variant == "sm":
            media = True
        else:
            declaration = ""
    if declaration:
        rule = f"{selector}{{{declaration}}}"
        rules.append(f"@media(min-width:640px){{{rule}}}" if media else rule)

reset = """
*,::before,::after{box-sizing:border-box;border-width:0;border-style:solid;border-color:#dee4dc}
html{line-height:1.5;-webkit-text-size-adjust:100%;font-family:Arial,sans-serif}
body,h1,h2,h3,h4,p,ul,ol{margin:0}button,input,select,textarea{font:inherit;color:inherit}
button{background:transparent;cursor:pointer}a{color:inherit;text-decoration:inherit}
img,svg{display:block;vertical-align:middle}input[type=checkbox]{appearance:auto;accent-color:#365641}
"""
target = root / "app/static/css/timebot.css"
target.write_text(reset + "\n".join(rules), encoding="utf-8")
print(f"Wrote {len(rules)} styles to {target}")
