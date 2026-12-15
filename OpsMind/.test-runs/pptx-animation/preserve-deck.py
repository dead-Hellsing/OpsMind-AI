from pathlib import Path, PurePosixPath
from xml.dom import Node, minidom
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

build = Path(__file__).resolve().parent
pres_ns = "http://schemas.openxmlformats.org/presentationml/2006/main"
rel_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
mc_ns = "http://schemas.openxmlformats.org/markup-compatibility/2006"
p = f"{{{pres_ns}}}"
expected_timing = {1: 3, 2: 4, 5: 29, 10: 12, 11: 4, 12: 4, 13: 4, 17: 13}
expected_clicks = {2: 1, 5: 2, 11: 1, 12: 1, 13: 1}

def slide_parts(deck):
    relationships = ET.fromstring(deck.read("ppt/_rels/presentation.xml.rels"))
    parts = {item.get("Id"): item.get("Target") for item in relationships}
    manifest = ET.fromstring(deck.read("ppt/presentation.xml"))
    return [str(PurePosixPath("ppt", parts[slide.get(f"{{{rel_ns}}}id")]))
            for slide in manifest.find(p + "sldIdLst")]

def export_motion(native, original, slide_number):
    src = minidom.parseString(original).documentElement
    generated = minidom.parseString(native).documentElement
    root_namespaces = {
        attr.name: attr.value for attr in generated.attributes.values()
        if (attr.name == "xmlns" or attr.prefix == "xmlns")
        and src.getAttribute(attr.name) != attr.value
    }
    fragments = []
    for child in generated.childNodes:
        if child.nodeType != Node.ELEMENT_NODE:
            continue
        is_motion = (child.namespaceURI == pres_ns and child.localName in
                     {"transition", "timing"})
        is_transition_choice = (child.namespaceURI == mc_ns and
                                child.localName == "AlternateContent" and
                                child.getElementsByTagNameNS(pres_ns, "transition"))
        if is_motion or is_transition_choice:
            for name, value in root_namespaces.items():
                if not child.hasAttribute(name):
                    child.setAttribute(name, value)
            fragments.append(child.toxml().encode("utf-8"))
    assert fragments, f"Missing animation XML for slide {slide_number}"
    motion = b"".join(fragments)
    closing = b"</p:sld>"
    assert original.count(closing) == 1
    animated = original.replace(closing, motion + closing, 1)
    slide = ET.fromstring(animated)
    assert len(list(slide.iter(p + "fade"))) >= 1, slide_number
    for effect in slide.iter(p + "transition"):
        assert effect.get("advTm") is None, (slide_number, effect.attrib)
        assert effect.get("advClick", "1") in ("true", "1")
    timing = slide.find(p + "timing")
    if slide_number in expected_timing:
        assert timing is not None, slide_number
        targets = [item.get("spid") for item in timing.iter(p + "spTgt")]
        available_ids = {item.get("id") for item in slide.iter(p + "cNvPr")}
        assert set(targets) <= available_ids, (slide_number, targets)
        fades = [e for e in timing.iter(p + "cTn") if e.get("presetClass") == "entr"]
        assert len(fades) == expected_timing[slide_number], (slide_number, len(fades))
        clicks = sum(e.get("nodeType") == "clickEffect" for e in fades)
        assert clicks == expected_clicks.get(slide_number, 0), (slide_number, clicks)
    else:
        assert timing is None, slide_number
    assert animated.replace(motion, b"", 1) == original
    return animated

with ZipFile(build / "source.pptx") as source, ZipFile(build / "native-animation.pptx") as native:
    source_slides, native_slides = slide_parts(source), slide_parts(native)
    assert len(source_slides) == len(native_slides) == 17
    edited_slides = {}
    for number, (source_part, native_part) in enumerate(zip(source_slides, native_slides), 1):
        before = source.read(source_part)
        after = native.read(native_part)
        source_root = ET.fromstring(before)
        native_root = ET.fromstring(after)
        assert [e.get("id") for e in source_root.iter(p + "cNvPr")] == [
            e.get("id") for e in native_root.iter(p + "cNvPr")
        ], number
        edited_slides[source_part] = export_motion(after, before, number)
    with ZipFile(build / "candidate.pptx", "w", ZIP_DEFLATED) as output:
        for name in source.namelist():
            output.writestr(name, edited_slides.get(name, source.read(name)))

with ZipFile(build / "candidate.pptx") as candidate, ZipFile(build / "source.pptx") as source:
    assert candidate.testzip() is None
    assert candidate.namelist() == source.namelist()
    assert all(candidate.read(name) == source.read(name)
               for name in source.namelist() if name not in edited_slides)
print("Preserved all source parts except native motion tags on 17 slides.")
