// A tile: the whole photo (or a file's card), its round mark, its star; the
// current one shows a translucent bar with ITS verbs. Clicks are passed on
// to Python (page.rows), which decides.
//
// Scrolling makes and recycles tiles by the hundred: a tile only holds what
// every tile shows; the rest (the bar, the card, the shade) is made where it
// is needed, by a Loader.
import QtQuick
import QtQuick.Controls

Item {
    id: tile
    objectName: "tile-" + t.i
    property var t  // i, w, h, name, image, src, ext, checked, checkable, stars, caption, current, version, copies, video, away
    signal focusGrid()
    signal menu(int i, Item anchor)
    width: t.w
    height: t.h

    Rectangle { anchors.fill: parent; color: colours.tile; radius: 8 }
    Image {
        anchors.fill: parent
        visible: t.image
        // « …~ »: a thumbnail still to make; once made (ThumbMaker), its plain address,
        // here only (the row made again made every tile of it again).
        id: picture
        readonly property string plain: t.src.replace(/~$/, "")
        property string made: ""
        source: made === plain && plain !== "" ? plain : t.src
        Connections {
            target: thumbMaker
            enabled: t.src.endsWith("~")
            function onMade(addresses) { if (addresses.indexOf(picture.plain) >= 0) picture.made = picture.plain }
        }
        asynchronous: true
        fillMode: Image.PreserveAspectCrop
        mipmap: true
        opacity: status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 140 } }
        // --bench: how long the tile waited for its photo, from the first asking (« …~ »:
        // nothing while it is made) to the photo itself, once.
        onSourceChanged: if (thumbWatch) thumbWatch.asked(String(source).replace(/~$/, ""))
        onStatusChanged: if (status === Image.Ready && implicitWidth > 1 && thumbWatch)
            thumbWatch.shown(String(source).replace(/~$/, ""))
    }
    Loader {  // A file without a preview: its kind, its name.
        active: !t.image
        anchors.centerIn: parent
        width: parent.width - 20
        sourceComponent: Column {
            spacing: 6
            Txt {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: t.ext
                font.pixelSize: 24; font.weight: Font.Bold
                color: colours.muted
            }
            Txt {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: t.name
                font.pixelSize: page.display.fontSize - 3
                color: colours.muted
                visible: !t.current
            }
        }
    }

    MouseArea {  // The photo itself: current photo, Ctrl, Shift, double click.
        id: body
        anchors.fill: parent
        hoverEnabled: true
        onClicked: (mouse) => { tile.focusGrid(); page.rows.press(t.i, mouse.modifiers) }
        onDoubleClicked: page.rows.doubleClick(t.i)
    }

    Loader {  // A card (a camera): its name and what it says, always shown (above the bar if current).
        active: !!t.caption
        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.bottomMargin: t.current ? 40 : 0
        height: 58
        sourceComponent: Rectangle {
            gradient: Gradient {
                GradientStop { position: 0; color: "#00000000" }
                GradientStop { position: 0.35; color: "#99000000" }
                GradientStop { position: 1; color: "#CC000000" }
            }
            Column {
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.margins: 10
                Txt { width: parent.width; text: t.name; color: "white"; font.weight: Font.DemiBold; elide: Text.ElideRight }
                Txt { width: parent.width; text: t.caption; color: "#DDFFFFFF"; font.pixelSize: page.display.fontSize - 3; elide: Text.ElideRight }
            }
        }
    }

    Loader {  // A disk unplugged: said in a corner, out of the bar's way.
        active: !!t.away && !t.current
        anchors.left: parent.left; anchors.bottom: parent.bottom
        anchors.margins: 8
        sourceComponent: Rectangle {
            width: awayWord.implicitWidth + 14; height: awayWord.implicitHeight + 6
            radius: height / 2
            color: "#CC141414"
            Txt { id: awayWord; anchors.centerIn: parent; color: "white"; text: "Débranché"
                  font.pixelSize: page.display.fontSize - 4; font.weight: Font.Medium }
        }
    }

    // What stands for others not shown (presentation/originals), above the bar if current.
    component Badge: Rectangle {
        property string word
        property bool door: true  // A click does something.
        property bool quiet: false
        property string tip
        signal clicked()
        width: badgeWord.implicitWidth + 16; height: badgeWord.implicitHeight + 8
        radius: height / 2
        color: badgeArea.containsMouse && door ? colours.accent_light : "white"
        border.width: 1
        border.color: quiet ? colours.muted : colours.accent
        property alias hovered: badgeArea.containsMouse
        Txt {
            id: badgeWord
            anchors.centerIn: parent
            text: parent.word
            color: parent.quiet ? colours.text : colours.accent_dark
            font.pixelSize: page.display.fontSize - 4; font.weight: Font.DemiBold
        }
        MouseArea {
            id: badgeArea
            anchors.fill: parent
            anchors.margins: -4
            enabled: parent.door
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: { tile.focusGrid(); parent.clicked() }
            ToolTip.visible: containsMouse && parent.tip !== ""
            ToolTip.delay: 500
            ToolTip.text: parent.tip
        }
    }
    // « Version ▸ »: its original hidden, a click shows it beside it; « Version ◂ »: hides it again.
    Loader {
        id: versionBadge
        active: !!t.version
        anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.rightMargin: 8; anchors.bottomMargin: t.current ? 48 : 8
        sourceComponent: Badge {
            door: /^(raw_)?(under|beside)$/.test(t.version)
            quiet: t.version === "original" || t.version === "raw"
            word: ({ under: "Version ▸", beside: "Version ◂", version: "Version", original: "Original",
                     raw_under: "RAW ▸", raw_beside: "RAW ◂", raw: "RAW" })[t.version] || ""
            tip: ({ under: "Montrer l'original à côté", beside: "Masquer l'original",
                    raw_under: "Montrer le fichier RAW à côté", raw_beside: "Masquer le fichier RAW" })[t.version] || ""
            onClicked: page.originals.toggle(t.i)
        }
    }
    // « ×2 ▸ »: the same file elsewhere, hidden; a click shows it.
    Loader {
        active: !!t.copies
        anchors.right: versionBadge.active ? versionBadge.left : parent.right; anchors.bottom: parent.bottom
        anchors.rightMargin: versionBadge.active ? 6 : 8; anchors.bottomMargin: t.current ? 48 : 8
        sourceComponent: Badge {
            objectName: "copies-" + t.i
            door: t.copies !== "Copie"
            quiet: !door
            word: t.copies
            tip: hovered ? page.originals.where(t.i) : ""
            onClicked: page.originals.toggleCopies(t.i)
        }
    }
    Loader {  // A video: not a photo.
        active: !!t.video
        anchors.centerIn: parent
        sourceComponent: Rectangle {
            width: 44; height: 44; radius: 22
            color: "#99141414"
            border.width: 1.5; border.color: "#DDFFFFFF"
            Txt { anchors.centerIn: parent; anchors.horizontalCenterOffset: 2; text: "▶"; color: "white"; font.pixelSize: 18 }
        }
    }

    Loader {  // Hover: the name, on a shade.
        active: t.image && body.containsMouse && !t.current && !t.caption
        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        height: 36
        sourceComponent: Rectangle {
            gradient: Gradient {
                GradientStop { position: 0; color: "#00000000" }
                GradientStop { position: 1; color: "#99000000" }
            }
            Txt {
                anchors.fill: parent
                anchors.leftMargin: 10; anchors.rightMargin: 10
                text: t.name
                color: "white"; font.pixelSize: page.display.fontSize - 3
            }
        }
    }

    // The current photo's bar: the trash alone on the left, the other verbs
    // on the right; the middle is still the photo, so a click meant for the
    // photo never throws it away. Each button takes only its square.
    Loader {
        active: t.current
        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        height: 40
        sourceComponent: Item {
            Rectangle { anchors.fill: parent; color: "#AA141414" }  // The mask rounds its corners.
            // Its own verbs, by its traits and its width (quick/actions.py:
            // bar): in the trash, put back and see; else the trash, the stars,
            // see large, as many as fit.
            readonly property var buttons: tile.buttons
            Row {
                anchors.left: parent.left; anchors.leftMargin: 2
                anchors.verticalCenter: parent.verticalCenter
                Repeater {
                    model: parent.parent.buttons.filter(b => b.side === "left")
                    BarButton { verb: modelData }
                }
            }
            Row {
                anchors.right: parent.right; anchors.rightMargin: 2
                anchors.verticalCenter: parent.verticalCenter
                Repeater {
                    model: parent.parent.buttons.filter(b => b.side === "right")
                    BarButton { verb: modelData }
                }
            }
        }
    }

    // Rounded corners: the page's colour over the photo's corners, cheaper than a mask.
    Rectangle {
        anchors.fill: parent
        anchors.margins: -8
        radius: 16
        color: "transparent"
        border.width: 8
        border.color: colours.background
    }
    Rectangle {  // Checked: the blue frame.
        anchors.fill: parent
        radius: 8
        color: "transparent"
        visible: t.checked && t.checkable
        border.width: 3
        border.color: colours.accent
    }
    Rectangle {  // Current: a thin dark frame, for the keyboard.
        anchors.fill: parent
        anchors.margins: t.checked && t.checkable ? 3 : 0
        radius: 8
        color: "transparent"
        visible: t.current
        border.width: 2
        border.color: colours.text
        opacity: 0.55
    }

    // The current photo's bar, asked of Python for it alone.
    readonly property var buttons: t.current ? page.actions.bar(t.i, t.stars, t.w) : []

    Row {  // Its stars, 0 to 3, unless its bar's button shows them.
        visible: t.stars > 0 && !tile.buttons.some(b => b.showsState)
        anchors.left: parent.left; anchors.top: parent.top
        anchors.margins: 8
        spacing: 1
        Repeater {
            model: t.stars
            Image {
                source: "image://icon/favorite/" + colours.star
                sourceSize: Qt.size(40, 40)
                width: 20; height: 20
            }
        }
    }

    // The round mark: one click checks or unchecks.
    Rectangle {
        objectName: "mark-" + t.i
        visible: t.checkable
        anchors.top: parent.top; anchors.right: parent.right
        anchors.margins: 8
        width: 28; height: 28; radius: 14
        color: t.checked ? colours.accent : (markArea.containsMouse ? "#F2FFFFFF" : "#B3FFFFFF")
        border.width: t.checked ? 2 : 1.5
        border.color: t.checked ? "white" : "#8C5F5F5A"
        Image {
            visible: t.checked
            source: t.checked ? "image://icon/check/white" : ""
            anchors.centerIn: parent
            sourceSize: Qt.size(36, 36)
            width: 18; height: 18
        }
        MouseArea {
            id: markArea
            anchors.fill: parent
            anchors.margins: -6
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: { tile.focusGrid(); page.rows.mark(t.i) }
        }
    }

    // A button of the bar: an action of this photo ({key, icon, tint, tip});
    // without a key, « … », its menu.
    component BarButton: AbstractButton {
        id: bb
        property var verb
        readonly property string glyph: verb.icon
        readonly property string colour: verb.tint ? colours[verb.tint] : "white"
        readonly property string tip: verb.tip
        onClicked: verb.key ? page.actions.item(verb.key).triggerOn(t.i) : tile.menu(t.i, bb)
        width: verb.width; height: 36
        hoverEnabled: true
        focusPolicy: Qt.NoFocus
        ToolTip.visible: hovered
        ToolTip.text: tip
        ToolTip.delay: 600
        background: Rectangle { radius: 6; color: bb.hovered ? "#33FFFFFF" : "transparent" }
        contentItem: Item {
            Image {
                anchors.centerIn: parent
                width: 20; height: 20
                source: "image://icon/" + bb.glyph + "/" + bb.colour
                sourceSize: Qt.size(40, 40)
            }
        }
    }
}
