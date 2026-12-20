// « En grand », a display of the page (docs/maquette/VueEnGrand.html): in the
// grid's place, in the page's charter. Two levels only, as in the grid: each
// photo has the grid's marks (round mark, blue frame when checked, the
// current one ringed) and its translucent bar; nothing under it but its
// caption; the checked photos are the bottom bar's. The strip below shows
// the whole sequence. Python (quick/viewer.py) composes the page; this only
// draws it and passes clicks and keys on.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: big
    color: colours.stage
    visible: page.viewer.shown
    focus: visible

    Keys.onPressed: (event) => {
        const v = page.viewer
        if (event.key === Qt.Key_Left) v.previous()
        else if (event.key === Qt.Key_Right) v.next()
        else if (event.key === Qt.Key_Space) v.toggleCurrent()
        else if (event.key === Qt.Key_Delete) v.trashCurrent()
        else if (event.key === Qt.Key_I) page.sheet.toggle()
        else if (event.key === Qt.Key_R) v.editCurrent()
        else if (event.key === Qt.Key_Escape) page.display.setKind("grid")
        else if (event.key === Qt.Key_1) v.setTemplate("one")
        else if (event.key === Qt.Key_2) v.setTemplate("two")
        else if (event.key === Qt.Key_4) v.setTemplate("four")
        else return
        event.accepted = true
    }
    MouseArea { anchors.fill: parent; onPressed: (m) => { big.forceActiveFocus(); m.accepted = false } }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // -- the head of the stage: what, where, how many at a time, the panels ----
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 50
            color: colours.background
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: colours.border }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20; anchors.rightMargin: 16
                spacing: 14
                Txt { text: page.viewer.title; font.weight: Font.Bold }
                Txt { text: page.viewer.where; color: colours.muted; Layout.fillWidth: true }
                Txt { text: "Afficher"; color: colours.muted; visible: !page.retouch.shown }
                Rectangle {  // 1 · 2 · 4, side by side (retouching: one photo).
                    visible: !page.retouch.shown
                    implicitWidth: choices.width + 2; implicitHeight: 34
                    radius: 8; color: colours.panel
                    border.color: colours.border_strong
                    clip: true
                    Row {
                        id: choices
                        x: 1; y: 1
                        Repeater {
                            model: page.viewer.templates
                            AbstractButton {
                                width: 42; height: 32
                                focusPolicy: Qt.NoFocus
                                hoverEnabled: true
                                readonly property bool chosen: modelData.key === page.viewer.template
                                ToolTip.visible: hovered
                                ToolTip.text: modelData.label === "1" ? "Une photo à la fois (1)"
                                              : modelData.label + " photos à la fois (" + modelData.label + ")"
                                ToolTip.delay: 600
                                background: Rectangle { color: parent.chosen ? colours.accent_light : "transparent" }
                                contentItem: Txt {
                                    text: modelData.label
                                    horizontalAlignment: Text.AlignHCenter
                                    color: parent.chosen ? colours.accent_dark : colours.muted
                                    font.weight: Font.DemiBold
                                }
                                onClicked: page.viewer.setTemplate(modelData.key)
                            }
                        }
                    }
                }
                Btn {
                    visible: !page.retouch.shown  // Retouching: the panel's tabs say it.
                    text: "Fiche"
                    small: true
                    primary: page.sheet.shown
                    tip: "Ce qu'est la photo courante : quand, où, qui, quoi ; à écrire ici (touche I)"
                    onClicked: page.sheet.toggle()
                }
                Btn {
                    visible: !page.retouch.shown
                    text: "Retoucher"
                    small: true
                    tip: "Retoucher la photo courante (touche R)"
                    onClicked: page.viewer.editCurrent()
                }
                Btn {  // Held: the original.
                    visible: page.retouch.shown
                    text: "◐ Avant / après"
                    small: true
                    tip: "Tenir enfoncé : la photo d'origine"
                    onPressedChanged: page.retouch.setComparing(pressed)
                }
                Btn {
                    visible: page.retouch.shown
                    text: "Revenir à l'original"
                    small: true
                    enabled: page.retouch.values.edited
                    tip: "Retirer toutes les retouches de cette photo (« Annuler » les remet)"
                    onClicked: page.retouch.original()
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // -- the photos, the arrows over the stage's sides ----------------------
            Item {
                id: stage
                Layout.fillWidth: true
                Layout.fillHeight: true

                Item {
                    id: sheet
                    anchors.fill: parent
                    anchors.leftMargin: 72; anchors.rightMargin: 72
                    anchors.topMargin: 20; anchors.bottomMargin: page.retouch.shown ? 66 : 12
                    Repeater {
                        // By number, not by the list: another page, another photo
                        // chosen, the frames stay and only what they show changes
                        // (a new list made them again: the photos blinked).
                        model: page.viewer.frames.length
                        delegate: Item {
                            id: frame
                            required property int index
                            readonly property var f: page.viewer.frames[index] || {}
                            // 24 px between the frames, as in the mockup.
                            x: f.x * (sheet.width + 24); y: f.y * (sheet.height + 24)
                            width: f.w * (sheet.width + 24) - 24; height: f.h * (sheet.height + 24) - 24
                            visible: !f.empty

                            Item {  // Where the photo goes: all but its caption.
                                id: area
                                clip: !!f.crop  // A photo turned: its corners stay inside.
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                                anchors.bottom: words.top; anchors.bottomMargin: words.visible ? 10 : 0
                                Image {
                                    id: picture
                                    anchors.fill: parent
                                    anchors.margins: 6  // Room for the ring.
                                    // Retouching: turned on the screen, the dial held as it moves.
                                    rotation: f.crop ? (dial.pressed ? dial.value : f.crop.degrees) : 0
                                    fillMode: Image.PreserveAspectFit
                                    asynchronous: true
                                    cache: false
                                    // By steps of 200 px: resizing the window does not read the photo again at each pixel.
                                    sourceSize: Qt.size(Math.ceil(width * Screen.devicePixelRatio / 200) * 200,
                                                        Math.ceil(height * Screen.devicePixelRatio / 200) * 200)
                                    source: f.image || ""
                                }
                                Txt {
                                    anchors.centerIn: parent
                                    width: parent.width - 40
                                    visible: !f.image || picture.status === Image.Error
                                    text: f.image ? "Cette photo ne peut pas être affichée :\n" + f.name
                                                  : f.name + "\n\n« … » puis « Ouvrir » le montre avec l'application habituelle."
                                    color: colours.muted
                                    wrapMode: Text.Wrap
                                    horizontalAlignment: Text.AlignHCenter
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    onClicked: { big.forceActiveFocus(); page.viewer.choose(f.path) }
                                }

                                // The photo's marks and bar, on the photo as it is drawn.
                                Item {
                                    id: shot
                                    readonly property bool ready: picture.status === Image.Ready || !f.image
                                    anchors.centerIn: picture
                                    width: f.image ? picture.paintedWidth : Math.min(picture.width, 360)
                                    height: f.image ? picture.paintedHeight : Math.min(picture.height, 240)
                                    visible: ready && width > 0

                                    Rectangle {  // A file without a picture: a card.
                                        anchors.fill: parent
                                        visible: !f.image
                                        color: colours.tile; radius: 10
                                    }
                                    Rectangle {  // Rounded corners: the stage's colour over the photo's corners.
                                        anchors.fill: parent
                                        anchors.margins: -8
                                        radius: 18
                                        color: "transparent"
                                        border.width: 8
                                        border.color: colours.stage
                                    }
                                    Rectangle {  // Checked: the blue frame.
                                        anchors.fill: parent
                                        radius: 10
                                        color: "transparent"
                                        visible: f.checked && f.checkable
                                        border.width: 4
                                        border.color: colours.accent
                                    }
                                    Rectangle {  // The current one, among several: a dark ring outside.
                                        anchors.fill: parent
                                        anchors.margins: -5
                                        radius: 14
                                        color: "transparent"
                                        visible: f.ring
                                        border.width: 2
                                        border.color: colours.text
                                    }

                                    Row {  // Its stars, 0 to 3, unless its bar shows them.
                                        visible: f.stars > 0 && !shot.buttons.some(b => b.showsState)
                                        anchors.left: parent.left; anchors.top: parent.top
                                        anchors.margins: 12
                                        spacing: 1
                                        Repeater {
                                            model: f.stars
                                            Image {
                                                source: "image://icon/favorite/" + colours.star
                                                sourceSize: Qt.size(48, 48)
                                                width: 24; height: 24
                                            }
                                        }
                                    }

                                    // Retouching: the crop frame on the photo uncropped; its
                                    // edges and corners drawn, the frame moved; let go: the recipe.
                                    Item {
                                        id: cropper
                                        visible: !!f.crop
                                        anchors.fill: parent
                                        z: 2
                                        property real x0: 0
                                        property real y0: 0
                                        property real x1: 1
                                        property real y1: 1
                                        readonly property var given: f.crop
                                        readonly property real ratio: page.retouch.ratioValue
                                        // The part the straightening keeps (core/edits.inner_scale): the
                                        // frame's parts are of it, centred on the photo turned.
                                        readonly property real angle: picture.rotation
                                        readonly property real inner: {
                                            const a = Math.abs(angle) * Math.PI / 180, c = Math.cos(a), s = Math.sin(a)
                                            return Math.min(width / (width * c + height * s), height / (width * s + height * c))
                                        }
                                        readonly property real innerW: width * inner
                                        readonly property real innerH: height * inner
                                        readonly property real innerX: (width - innerW) / 2
                                        readonly property real innerY: (height - innerH) / 2
                                        function reset() {
                                            if (!given) return
                                            x0 = given.x; y0 = given.y; x1 = given.x + given.w; y1 = given.y + given.h
                                        }
                                        onGivenChanged: reset()
                                        Component.onCompleted: reset()
                                        function commit() { page.retouch.crop(x0, y0, x1 - x0, y1 - y0) }
                                        // An edge or a corner moved to (px, py), in parts; ``sx``, ``sy``: which.
                                        function drag(sx, sy, px, py) {
                                            const least = 0.05
                                            if (sx < 0) x0 = Math.max(0, Math.min(px, x1 - least))
                                            if (sx > 0) x1 = Math.min(1, Math.max(px, x0 + least))
                                            if (sy < 0) y0 = Math.max(0, Math.min(py, y1 - least))
                                            if (sy > 0) y1 = Math.min(1, Math.max(py, y0 + least))
                                            if (ratio > 0 && sx !== 0 && sy !== 0) {  // Its proportions kept.
                                                const h = (x1 - x0) * innerW / ratio / innerH
                                                if (sy < 0) y0 = Math.max(0, y1 - h); else y1 = Math.min(1, y0 + h)
                                            }
                                        }
                                        readonly property real edgeL: innerX + x0 * innerW
                                        readonly property real edgeT: innerY + y0 * innerH
                                        readonly property real edgeR: innerX + x1 * innerW
                                        readonly property real edgeB: innerY + y1 * innerH
                                        // Outside the frame, shaded (the turned photo's corners too).
                                        Rectangle { x: -2000; y: -2000; width: parent.width + 4000; height: cropper.edgeT + 2000; color: "#8C141412" }
                                        Rectangle { x: -2000; y: cropper.edgeB; width: parent.width + 4000; height: 2000; color: "#8C141412" }
                                        Rectangle { x: -2000; y: cropper.edgeT; width: cropper.edgeL + 2000; height: cropper.edgeB - cropper.edgeT; color: "#8C141412" }
                                        Rectangle { x: cropper.edgeR; y: cropper.edgeT; width: 2000
                                                    height: cropper.edgeB - cropper.edgeT; color: "#8C141412" }
                                        Rectangle {  // The frame, its thirds.
                                            id: box
                                            x: cropper.edgeL; y: cropper.edgeT
                                            width: cropper.edgeR - cropper.edgeL; height: cropper.edgeB - cropper.edgeT
                                            color: "transparent"; border.color: "white"; border.width: 2
                                            Repeater {
                                                model: 2
                                                Rectangle { x: box.width * (index + 1) / 3; width: 1; height: box.height; color: "#8CFFFFFF" }
                                            }
                                            Repeater {
                                                model: 2
                                                Rectangle { y: box.height * (index + 1) / 3; height: 1; width: box.width; color: "#8CFFFFFF" }
                                            }
                                            MouseArea {  // Inside: the whole frame moves.
                                                anchors.fill: parent; anchors.margins: 14
                                                cursorShape: Qt.SizeAllCursor
                                                property point from
                                                property real fx: 0
                                                property real fy: 0
                                                onPressed: (m) => { from = mapToItem(cropper, m.x, m.y); fx = cropper.x0; fy = cropper.y0 }
                                                onPositionChanged: (m) => {
                                                    const p = mapToItem(cropper, m.x, m.y)
                                                    const w = cropper.x1 - cropper.x0, h = cropper.y1 - cropper.y0
                                                    const nx = Math.max(0, Math.min(1 - w, fx + (p.x - from.x) / cropper.innerW))
                                                    const ny = Math.max(0, Math.min(1 - h, fy + (p.y - from.y) / cropper.innerH))
                                                    cropper.x0 = nx; cropper.x1 = nx + w; cropper.y0 = ny; cropper.y1 = ny + h
                                                }
                                                onReleased: cropper.commit()
                                            }
                                        }
                                        // Its handles: the corners, and the edges when the proportions are free.
                                        Repeater {
                                            model: [[-1, -1], [1, -1], [-1, 1], [1, 1], [0, -1], [0, 1], [-1, 0], [1, 0]]
                                            Rectangle {
                                                readonly property int sx: modelData[0]
                                                readonly property int sy: modelData[1]
                                                visible: cropper.ratio === 0 || (sx !== 0 && sy !== 0)
                                                width: sx === 0 ? 34 : (sy === 0 ? 6 : 16)
                                                height: sy === 0 ? 34 : (sx === 0 ? 6 : 16)
                                                radius: 3
                                                color: "white"
                                                x: (sx < 0 ? cropper.edgeL : sx > 0 ? cropper.edgeR : (cropper.edgeL + cropper.edgeR) / 2) - width / 2
                                                y: (sy < 0 ? cropper.edgeT : sy > 0 ? cropper.edgeB : (cropper.edgeT + cropper.edgeB) / 2) - height / 2
                                                MouseArea {
                                                    anchors.fill: parent; anchors.margins: -12
                                                    cursorShape: sx === 0 ? Qt.SizeVerCursor : sy === 0 ? Qt.SizeHorCursor
                                                                 : (sx === sy ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor)
                                                    onPositionChanged: (m) => {
                                                        const p = mapToItem(cropper, m.x, m.y)
                                                        cropper.drag(sx, sy, (p.x - cropper.innerX) / cropper.innerW,
                                                                     (p.y - cropper.innerY) / cropper.innerH)
                                                    }
                                                    onReleased: cropper.commit()
                                                }
                                            }
                                        }
                                    }

                                    // The round mark: one click checks or unchecks.
                                    Rectangle {
                                        visible: f.checkable
                                        anchors.top: parent.top; anchors.right: parent.right
                                        anchors.margins: 12
                                        width: 32; height: 32; radius: 16
                                        color: f.checked ? colours.accent : (markArea.containsMouse ? "#F2FFFFFF" : "#B3FFFFFF")
                                        border.width: f.checked ? 2 : 1.5
                                        border.color: f.checked ? "white" : "#8C5F5F5A"
                                        Image {
                                            visible: f.checked
                                            source: f.checked ? "image://icon/check/white" : ""
                                            anchors.centerIn: parent
                                            sourceSize: Qt.size(40, 40)
                                            width: 20; height: 20
                                        }
                                        MouseArea {
                                            id: markArea
                                            anchors.fill: parent
                                            anchors.margins: -6
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: { big.forceActiveFocus(); page.viewer.toggleCheck(f.path) }
                                        }
                                    }

                                    // The current photo's bar, as in the grid: the trash
                                    // alone on the left, its other verbs on the right.
                                    readonly property var buttons: f.current ? page.viewer.bar(f.path, f.stars, width) : []
                                    Item {
                                        visible: f.current && !f.crop  // Retouching: the crop frame instead.
                                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                        height: 46
                                        Rectangle { anchors.fill: parent; color: "#8C141412" }
                                        Row {
                                            anchors.left: parent.left; anchors.leftMargin: 6
                                            anchors.verticalCenter: parent.verticalCenter
                                            Repeater {
                                                model: shot.buttons.filter(b => b.side === "left")
                                                BarButton { verb: modelData; path: f.path }
                                            }
                                        }
                                        Row {
                                            anchors.right: parent.right; anchors.rightMargin: 6
                                            anchors.verticalCenter: parent.verticalCenter
                                            Repeater {
                                                model: shot.buttons.filter(b => b.side === "right")
                                                BarButton { verb: modelData; path: f.path; frameWidth: shot.width }
                                            }
                                        }
                                    }
                                }
                            }

                            Txt {  // Its caption in the album shown: a click writes it.
                                id: words
                                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                visible: !f.empty && (f.caption || "") !== ""
                                height: visible ? implicitHeight : 0
                                text: f.caption ? "« " + f.caption + " »" : ""
                                color: colours.text
                                font.italic: true
                                wrapMode: Text.Wrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                                horizontalAlignment: Text.AlignHCenter
                                MouseArea { anchors.fill: parent; onClicked: page.viewer.caption(f.path) }
                            }
                        }
                    }
                    MenuPopup { id: menu; menuWidth: 300 }
                }

                // Retouching: under the photo, in the middle, the straightening dial.
                Rectangle {
                    visible: page.retouch.shown
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom; anchors.bottomMargin: 10
                    width: dialRow.implicitWidth + 28; height: 44; radius: 10
                    color: colours.panel; border.color: colours.border
                    z: 3
                    RowLayout {
                        id: dialRow
                        anchors.centerIn: parent
                        spacing: 10
                        Txt { text: "Redresser"; color: colours.muted; font.pixelSize: page.display.fontSize - 3 }
                        Txt { text: "−45°"; color: colours.muted; font.pixelSize: page.display.fontSize - 4 }
                        Slider {
                            id: dial
                            Layout.preferredWidth: 300
                            from: -45; to: 45; stepSize: 0.5
                            value: page.retouch.values.degrees || 0
                            focusPolicy: Qt.NoFocus
                            onPressedChanged: if (!pressed && value !== page.retouch.values.degrees) page.retouch.straighten(value)
                            background: Rectangle {
                                x: dial.leftPadding; y: dial.topPadding + dial.availableHeight / 2 - 5
                                width: dial.availableWidth; height: 10; color: "transparent"
                                Repeater {
                                    model: 19
                                    Rectangle { x: index * (parent.width - 1) / 18; width: 1; height: index % 3 === 0 ? 10 : 6
                                                y: index % 3 === 0 ? 0 : 2; color: colours.border_strong }
                                }
                            }
                            handle: Rectangle {
                                x: dial.leftPadding + dial.visualPosition * (dial.availableWidth - width)
                                y: dial.topPadding + dial.availableHeight / 2 - height / 2
                                width: 3; height: 24; radius: 1; color: colours.accent
                            }
                        }
                        Txt { text: "+45°"; color: colours.muted; font.pixelSize: page.display.fontSize - 4 }
                        Txt {
                            Layout.preferredWidth: 52
                            text: (dial.value > 0 ? "+" : dial.value < 0 ? "−" : "") + Math.abs(dial.value).toFixed(1).replace(".0", "").replace(".", ",") + "°"
                            color: colours.accent_dark; font.weight: Font.DemiBold; font.pixelSize: page.display.fontSize - 2
                        }
                    }
                }

                Arrow {
                    anchors.left: parent.left; anchors.leftMargin: 16
                    text: "‹"
                    enabled: page.viewer.canBack
                    tip: "Photos précédentes (←)"
                    onClicked: page.viewer.previous()
                }
                Arrow {
                    anchors.right: parent.right; anchors.rightMargin: 16
                    text: "›"
                    enabled: page.viewer.canOn
                    tip: "Photos suivantes (→)"
                    onClicked: page.viewer.next()
                }
            }
        }

        // -- the strip: the whole sequence in small, the grid's marks ------------------
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 92
            color: colours.background
            Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: colours.border }
            ListView {
                id: strip
                anchors.fill: parent
                anchors.leftMargin: 16; anchors.rightMargin: 16
                orientation: ListView.Horizontal
                spacing: 8
                clip: true
                model: page.viewer.strip
                currentIndex: page.viewer.stripIndex
                highlightFollowsCurrentItem: false
                onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
                onCountChanged: if (currentIndex >= 0) Qt.callLater(() => positionViewAtIndex(currentIndex, ListView.Center))
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: Row {
                    required property int index
                    required property string image
                    required property bool checked
                    required property string day
                    height: strip.height
                    spacing: 8
                    Item {  // The day, before its first photo, read upwards.
                        visible: day !== ""
                        width: 16; height: parent.height
                        Txt {
                            anchors.centerIn: parent
                            width: 64
                            text: day
                            rotation: -90
                            elide: Text.ElideNone
                            horizontalAlignment: Text.AlignHCenter
                            color: colours.muted
                            font.pixelSize: page.display.fontSize - 5
                            font.weight: Font.Bold
                            font.letterSpacing: 1
                        }
                    }
                    Item {
                        width: 72; height: 60
                        anchors.verticalCenter: parent.verticalCenter
                        readonly property bool shown: index === page.viewer.stripIndex
                        Rectangle { anchors.fill: parent; radius: 8; color: colours.tile }
                        Image {
                            anchors.fill: parent
                            source: image
                            visible: image !== ""
                            asynchronous: true
                            fillMode: Image.PreserveAspectCrop
                            sourceSize: Qt.size(144, 120)
                        }
                        Rectangle {  // Rounded corners.
                            anchors.fill: parent; anchors.margins: -6
                            radius: 14; color: "transparent"
                            border.width: 6; border.color: colours.background
                        }
                        Rectangle {
                            anchors.fill: parent; radius: 8; color: "transparent"
                            visible: checked
                            border.width: 3; border.color: colours.accent
                        }
                        Rectangle {
                            visible: checked
                            anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 4
                            width: 16; height: 16; radius: 8
                            color: colours.accent
                            Image { anchors.centerIn: parent; source: "image://icon/check/white"
                                    sourceSize: Qt.size(24, 24); width: 11; height: 11 }
                        }
                        Rectangle {  // The one shown: ringed.
                            anchors.fill: parent; anchors.margins: -4
                            radius: 11; color: "transparent"
                            visible: parent.shown
                            border.width: 2; border.color: colours.text
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: { big.forceActiveFocus(); page.viewer.showAt(index) }
                        }
                    }
                }
            }
        }
    }

    // A round arrow over the stage's side.
    component Arrow: AbstractButton {
        id: arrow
        property string tip
        anchors.verticalCenter: parent.verticalCenter
        width: 44; height: 44
        focusPolicy: Qt.NoFocus
        hoverEnabled: true
        opacity: enabled ? 1 : 0.35
        ToolTip.visible: hovered
        ToolTip.text: tip
        ToolTip.delay: 600
        background: Rectangle {
            radius: 22
            color: arrow.down ? colours.accent_light : colours.panel
            border.color: arrow.hovered ? colours.accent : colours.border_strong
        }
        contentItem: Txt {
            text: arrow.text
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            font.pixelSize: 24
        }
    }

    // A button of a photo's bar: one of its verbs ({key, icon, tint, tip});
    // without a key, « … », its menu.
    component BarButton: AbstractButton {
        id: bb
        property var verb
        property string path
        property int frameWidth: 0
        onClicked: {
            big.forceActiveFocus()  // First: the verb may change the page under it.
            if (verb.key) page.viewer.trigger(verb.key, path)
            else menu.show(page.viewer.menu(path, frameWidth), bb, true)
        }
        width: Math.max(verb.width, 40); height: 38
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        ToolTip.visible: hovered
        ToolTip.text: verb.tip
        ToolTip.delay: 600
        background: Rectangle { radius: 8; color: bb.hovered ? "#33FFFFFF" : "transparent" }
        contentItem: Item {
            Image {
                anchors.centerIn: parent
                width: 22; height: 22
                source: "image://icon/" + bb.verb.icon + "/" + (bb.verb.tint ? colours[bb.verb.tint] : "white")
                sourceSize: Qt.size(44, 44)
            }
        }
    }
}
