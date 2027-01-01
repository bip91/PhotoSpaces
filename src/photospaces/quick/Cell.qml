// An episode's cell (docs/maquette/Resume.html): its best photo, square, what
// it was under it (its event, its place), then its dates and count. Not a
// photo: no mark, no bar; the whole cell is a door to its photos, « … » holds
// what the person says of it (name, cut, join).
import QtQuick
import QtQuick.Controls

Item {
    id: cell
    objectName: "cell-" + t.i
    property var t  // i, w, h, image, name, src, ext, label, caption, door, episode, stars, current
    signal focusGrid()
    signal menu(int i, Item anchor)
    width: t.w
    height: t.h + captions.height

    Rectangle {
        id: frame
        width: t.w; height: t.h
        color: theme.margin > 0 && t.image ? colours.print : colours.tile; radius: 8 * theme.round
        readonly property bool lit: t.current || area.containsMouse
        border.width: lit ? 3 : theme.margin > 0 ? 1 : 0
        border.color: lit ? colours.accent : colours.print_edge

        Image {
            id: picture
            anchors.fill: parent
            anchors.margins: Math.max(frame.lit ? 3 : 0, theme.margin)
            visible: t.image
            // As a tile's: « …~ » while its thumbnail is made, then its plain address.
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
        }
        Txt {  // A file without a preview: its kind.
            visible: !t.image
            anchors.centerIn: parent
            text: t.ext
            color: colours.muted
        }
        Rectangle {  // Its stars, as on a tile.
            visible: t.stars > 0
            x: 8; y: 8
            width: stars.width + 14; height: 22; radius: 11
            color: "#73000000"
            Txt {
                id: stars
                anchors.centerIn: parent
                text: "★".repeat(t.stars)
                color: colours.star
                font.pixelSize: 13
            }
        }
    }

    Column {
        id: captions
        anchors.top: frame.bottom
        anchors.topMargin: 6
        width: t.w
        Txt {
            width: parent.width
            elide: Text.ElideRight
            tells: true
            text: t.label || " "
            font.weight: Font.DemiBold
            font.pixelSize: page.display.fontSize + theme.tellsMore
        }
        Txt {
            width: parent.width
            elide: Text.ElideRight
            text: t.caption || " "
            color: colours.muted
            font.pixelSize: page.display.fontSize - 3
        }
    }

    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: t.door ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: { cell.focusGrid(); page.rows.press(t.i, 0) }
        ToolTip.visible: containsMouse && t.door && !more.hovered
        ToolTip.delay: 800
        ToolTip.text: "Voir toutes ses photos"
    }

    // « … »: what the person says of the episode; on the cell hovered or current.
    Rectangle {
        id: more
        property bool hovered: moreArea.containsMouse
        visible: t.episode && (area.containsMouse || hovered || t.current)
        x: t.w - width - 8; y: 8
        width: 30; height: 30; radius: 6 * theme.round
        color: hovered ? colours.panel : "#EBFFFFFF"
        border.color: colours.border_strong
        border.width: hovered ? 1 : 0
        Txt { anchors.centerIn: parent; text: "…"; font.weight: Font.Bold }
        MouseArea {
            id: moreArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: { cell.focusGrid(); cell.menu(t.i, more) }
            ToolTip.visible: containsMouse
            ToolTip.delay: 500
            ToolTip.text: "Nommer cet épisode, le couper, le rattacher…"
        }
    }
}
