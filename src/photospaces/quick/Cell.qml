// A cell of « Les meilleures » (docs/maquette/Resume.html): the best photo of
// a month or a day, square, its period and count under it, then what it was.
// Not a photo: no mark, no bar; the whole cell is a door, a level down.
import QtQuick
import QtQuick.Controls

Item {
    id: cell
    objectName: "cell-" + t.i
    property var t  // i, w, h, image, name, src, ext, label, count, caption, stars, current
    signal focusGrid()
    width: t.w
    height: t.h + captions.height

    Rectangle {
        id: frame
        width: t.w; height: t.h
        color: colours.tile; radius: 8
        border.width: t.current || area.containsMouse ? 3 : 0
        border.color: colours.accent

        Image {
            id: picture
            anchors.fill: parent
            anchors.margins: frame.border.width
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
            text: "<b>" + t.label + "</b> · " + t.count
            textFormat: Text.StyledText
            font.pixelSize: page.display.fontSize - 1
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
        cursorShape: Qt.PointingHandCursor
        onClicked: { cell.focusGrid(); page.rows.press(t.i, 0) }
        ToolTip.visible: containsMouse
        ToolTip.delay: 800
        ToolTip.text: "Voir cette période, une photo par jour ou toutes ses photos"
    }
}
