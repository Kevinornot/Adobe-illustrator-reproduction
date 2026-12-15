#target illustrator
// Standalone ExtendScript. The builder supplies a validated object literal.
(function () {
    var plan = __ILLUSTRATOR_PLAN__;
    var folder = newRunFolder(), report = unused("Check.txt");
    var board, count = 0, textID = "", probeID = "", autoID = "", best = -1;
    var fontCache = {}, moveBy = Math.min(6, Math.max(1, plan.width / 50));

    function check(ok, reason) {
        if (!ok) { throw new Error(reason); }
    }

    function newRunFolder() {
        var root = new File($.fileName).parent.fullName, dir, i;
        for (i = 0; i < 32; i++) {
            dir = new Folder(root + "/AI_" + new Date().getTime() + "_" + Math.floor(Math.random() * 1000000));
            if (!dir.exists && !new File(dir.fullName).exists && dir.create()) {
                check(dir.getFiles().length === 0, "Expected an empty output folder");
                return dir;
            }
        }
        throw new Error("Cannot create an output folder beside the script");
    }

    function unused(name) {
        var file = new File(folder.fullName + "/" + encodeURIComponent(name));
        check(file.parent.fsName === folder.fsName && !file.exists && !new Folder(file.fullName).exists,
              "Unsafe or occupied output name: " + name);
        return file;
    }

    function log(message) {
        report.encoding = "UTF-8";
        check(report.open("a"), "Cannot open Check.txt");
        try { check(report.writeln(message), "Cannot write Check.txt"); }
        finally { report.close(); }
    }

    function xy(a, index) {
        index = index || 0;
        return [board[0] + a[index], board[1] - a[index + 1]];
    }

    function rgb(hex) {
        var c = new RGBColor();
        c.red = parseInt(hex.substr(1, 2), 16);
        c.green = parseInt(hex.substr(3, 2), 16);
        c.blue = parseInt(hex.substr(5, 2), 16);
        return c;
    }

    function paint(doc, path, colors) {
        if (typeof colors === "string") { return rgb(colors); }
        var g = doc.gradients.add(), stops = g.gradientStops, b = path.geometricBounds;
        var c = new GradientColor(), n = colors.length, i, stop;
        g.type = GradientType.RADIAL;
        stops[0].rampPoint = 0;
        stops[0].color = rgb(colors[0]);
        stops[1].rampPoint = 100;
        stops[1].color = rgb(colors[n - 1]);
        for (i = 1; i < n - 1; i++) {
            stop = stops.add();
            stop.rampPoint = 100 * i / (n - 1);
            stop.color = rgb(colors[i]);
        }
        c.gradient = g;
        c.origin = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2];
        c.length = Math.max(b[2] - b[0], b[1] - b[3]) / 2;
        return c;
    }

    function style(doc, path, spec) {
        path.filled = !!spec.fill;
        path.stroked = !!spec.stroke;
        if (path.filled) { path.fillColor = paint(doc, path, spec.fill); }
        if (path.stroked) {
            path.strokeColor = rgb(spec.stroke);
            path.strokeWidth = spec.width || 1;
            path.strokeDashes = spec.dash || [];
            path.strokeCap = StrokeCap.BUTTENDCAP;
        }
    }

    function fontFor(spec) {
        var east = /[\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]/.test(spec.value);
        var key = (east ? "east:" : "latin:") + (spec.font || ""), candidates, i, face;
        if (fontCache[key]) { return fontCache[key]; }
        candidates = east ? ["MicrosoftYaHei", "PingFangSC-Regular", "SourceHanSansSC-Regular",
            "NotoSansCJKsc-Regular", "SimSun", "HiraginoSansGB-W3", "MS-Gothic"] : [];
        candidates.push("ArialMT", "Helvetica", "MyriadPro-Regular");
        if (spec.font) { candidates.unshift(spec.font); }
        for (i = 0; i < candidates.length; i++) {
            try { face = app.textFonts.getByName(candidates[i]); } catch (e) { continue; }
            if (face) { break; }
        }
        if (!face) { face = app.textFonts[0]; }
        check(face, "No usable text font");
        log("Font " + (spec.font || "(auto)") + " -> " + face.name + " (check glyphs visually)");
        fontCache[key] = face;
        return face;
    }

    function label(parent, spec) {
        var t = parent.textFrames.pointText(xy(spec.at)), attrs;
        t.contents = spec.value.replace(/\r\n?|\n/g, "\r");
        attrs = t.textRange.characterAttributes;
        attrs.textFont = fontFor(spec);
        attrs.size = spec.size || 12;
        attrs.fillColor = rgb(spec.fill || "#000000");
        t.textRange.paragraphAttributes.justification = spec.align === "center" ? Justification.CENTER :
            (spec.align === "right" ? Justification.RIGHT : Justification.LEFT);
        // pointText already positioned the baseline. Illustrator 24 cannot set t.anchor.
        return t;
    }

    function curve(parent, spec) {
        var p = parent.pathItems.add(), anchors = [], points = spec.points, i, node;
        for (i = 0; i < points.length; i++) { anchors.push(xy(points[i])); }
        p.setEntirePath(anchors);
        p.closed = !!spec.closed;
        for (i = 0; i < points.length; i++) {
            if (points[i].length === 6) {
                node = p.pathPoints[i];
                node.pointType = PointType.CORNER;
                node.leftDirection = xy(points[i], 2);
                node.rightDirection = xy(points[i], 4);
            }
        }
        return p;
    }

    function arrow(doc, parent, spec) {
        var a = spec.start, b = spec.end, dx = b[0] - a[0], dy = b[1] - a[1];
        var len = Math.sqrt(dx * dx + dy * dy), h = spec.head || Math.min(7, len / 2), w = spec.width || 1;
        check(h > 0 && h < len, "Arrow head must be shorter than the arrow");
        var u = dx / len, v = dy / len, x = b[0] - h * u, y = b[1] - h * v;
        var r = Math.max(0.45 * h, 0.75 * w);
        draw(doc, parent, {kind: "path", name: "Shaft", points: [a, [x, y]],
            stroke: spec.stroke, width: w, dash: spec.dash});
        draw(doc, parent, {kind: "path", name: "Head", closed: true, fill: spec.stroke,
            points: [b, [x - r * v, y + r * u], [x + r * v, y - r * u]]});
    }

    function draw(doc, parent, spec) {
        var kind = spec.kind, item, b, pos, i, bounds, score;
        if (kind === "group" || kind === "arrow") {
            item = parent.groupItems.add();
        } else if (kind === "text") {
            item = label(parent, spec);
        } else {
            if (kind === "path") {
                item = curve(parent, spec);
            } else {
                b = spec.box;
                pos = xy(b);
                if (kind === "rect") { item = parent.pathItems.rectangle(pos[1], pos[0], b[2], b[3]); }
                else if (kind === "ellipse") { item = parent.pathItems.ellipse(pos[1], pos[0], b[2], b[3]); }
                else { throw new Error("Unknown item kind: " + kind); }
            }
            style(doc, item, spec);
        }
        item.name = spec.name || kind;
        item.note = "plan-" + (++count);
        if (typeof spec.opacity === "number") { item.opacity = spec.opacity; }
        item.zOrder(ZOrderMethod.BRINGTOFRONT);
        if (kind === "group") {
            for (i = 0; i < spec.items.length; i++) { draw(doc, item, spec.items[i]); }
        } else if (kind === "arrow") {
            arrow(doc, item, spec);
        }
        if (kind === "text") {
            if (!textID) { textID = item.note; }
        } else if (spec.probe) {
            probeID = item.note;
        } else if (parent.typename === "Layer") {
            bounds = item.geometricBounds;
            score = (bounds[2] + moveBy <= board[2] ? 2 : 0) + (kind === "group" ? 1 : 0);
            if (score > best) { autoID = item.note; best = score; }
        }
    }

    function render() {
        var doc = app.documents.add(DocumentColorSpace.RGB, plan.width, plan.height);
        var i, j, layer, spec;
        board = doc.artboards[0].artboardRect;
        for (i = 0; i < plan.layers.length; i++) {
            spec = plan.layers[i];
            layer = i === 0 ? doc.layers[0] : doc.layers.add();
            layer.name = spec.name;
            layer.zOrder(ZOrderMethod.BRINGTOFRONT);
            for (j = 0; j < spec.items.length; j++) { draw(doc, layer, spec.items[j]); }
        }
        probeID = probeID || autoID;
        log("Created layers=" + doc.layers.length + " items=" + count + " text=" + doc.textFrames.length);
        return doc;
    }

    // Notes give each native object a stable identity even when names repeat.
    function snapshot(doc) {
        app.redraw();
        var map = {}, i, it, id, data, rect = doc.artboards[0].artboardRect;
        check(doc.artboards.length === 1 && Math.abs(rect[2] - rect[0] - plan.width) < 0.1 &&
              Math.abs(rect[1] - rect[3] - plan.height) < 0.1, "Artboard size changed");
        check(doc.layers.length === plan.layers.length && doc.pageItems.length === count, "Object count changed");
        for (i = 0; i < plan.layers.length; i++) {
            check(doc.layers[plan.layers.length - 1 - i].name === plan.layers[i].name, "Layer order changed");
        }
        for (i = 0; i < count; i++) {
            it = doc.pageItems[i];
            id = it.note;
            check(/^plan-[0-9]+$/.test(id) && !map[id], "Missing or duplicate object note");
            data = {kind: it.typename, name: it.name, pos: it.geometricBounds,
                    parent: it.parent.typename === "Layer" ? "layer:" + it.parent.name : it.parent.note};
            if (it.typename === "TextFrame") {
                data.value = it.contents;
            }
            map[id] = data;
        }
        return map;
    }

    function verify(doc, expected) {
        var actual = snapshot(doc), i, j, id, a, b;
        for (i = 1; i <= count; i++) {
            id = "plan-" + i;
            a = actual[id];
            b = expected[id];
            check(a && b && a.kind === b.kind && a.name === b.name && a.parent === b.parent &&
                  a.value === b.value, "Object hierarchy or text changed: " + id);
            for (j = 0; j < b.pos.length; j++) {
                check(Math.abs(a.pos[j] - b.pos[j]) < 0.1, "Position changed: " + id);
            }
        }
    }

    function editCopy(doc) {
        var text, shape, i, it, wanted, x;
        for (i = 0; i < count; i++) {
            it = doc.pageItems[i];
            if (it.note === textID) { text = it; }
            if (it.note === probeID) { shape = it; }
        }
        if (textID) {
            check(text && text.typename === "TextFrame", "Missing text probe");
            wanted = text.contents + " [edit]";
            text.contents = wanted;
            check(text.contents === wanted, "Text edit failed");
            log("Edited text " + textID);
        } else { log("Text edit skipped: no text"); }
        if (probeID) {
            check(shape && shape.typename !== "TextFrame", "Missing shape probe");
            app.redraw();
            x = shape.geometricBounds[0];
            shape.translate(moveBy, 0);
            app.redraw();
            check(Math.abs(shape.geometricBounds[0] - x - moveBy) < 0.1, "Translation failed");
            log("Moved " + probeID + " by " + moveBy + " pt");
        } else { log("Move skipped: no shape"); }
        return snapshot(doc);
    }

    function onDisk(file) {
        check(file.exists && file.length > 0, "Missing or empty output: " + file.name);
    }

    function owned(doc, file) {
        onDisk(file);
        check(doc.fullName.fsName === file.fsName, "Unexpected document path");
    }

    function saveNew(doc, name) {
        var options = new IllustratorSaveOptions(), file = unused(name);
        options.pdfCompatible = true;
        doc.saveAs(file, options);
        owned(doc, file);
        log("Saved " + name);
        return file;
    }

    function closeSaved(doc, file) {
        owned(doc, file);
        check(doc.saved, "Document has unsaved changes, leaving it open");
        doc.close(SaveOptions.DONOTSAVECHANGES);
    }

    function reopen(file, expected) {
        onDisk(file);
        var before = app.documents.length, doc = app.open(file);
        check(app.documents.length === before + 1, "Expected a newly opened document");
        owned(doc, file);
        verify(doc, expected);
        log("Reopened and verified " + file.name);
        return doc;
    }

    function preview(doc, base) {
        var file = unused(base + ".png"), options = new ExportOptionsPNG24();
        options.artBoardClipping = true;
        options.antiAliasing = true;
        options.transparency = true;
        options.horizontalScale = options.verticalScale = 100;
        doc.exportFile(unused(base), ExportType.PNG24, options);
        onDisk(file);
        log("Exported " + file.name);
    }

    try {
        log("Illustrator " + app.version);
        check(typeof plan.name === "string" && plan.name && !/[\\\/:*?"<>|\x00-\x1f]|[. ]$/.test(plan.name),
              "Invalid file stem");
        var doc = render(), before = snapshot(doc);
        var original = saveNew(doc, plan.name + ".ai");
        closeSaved(doc, original);

        doc = reopen(original, before);
        preview(doc, "Original");
        var copy = saveNew(doc, plan.name + "_Edited.ai");
        var changed = editCopy(doc);
        owned(doc, copy);
        // PNG export may mark a document dirty in Illustrator 24. Export before saving.
        preview(doc, "Edited");
        doc.save();
        closeSaved(doc, copy);

        doc = reopen(copy, changed);
        // Never discard pending changes if the application marks a verified file dirty.
        if (doc.saved) { closeSaved(doc, copy); }
        else { log("Verified copy remains open because Illustrator reports unsaved changes"); }
        reopen(original, before);
        log("PASS");
    } catch (error) {
        log("FAIL line " + (error.line || "?") + ": " + error);
        throw error;
    }
}());
