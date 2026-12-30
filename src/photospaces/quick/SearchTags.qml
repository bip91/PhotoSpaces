// What is shown, under the band: the view chosen on the left is the first tag,
// every criterion a tag with its cross; then how many, and what to do with the
// search. As wide as the window: with big letters it goes on more lines.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: strip
    signal cleared()
    visible: page.search.tags.length > 0
    color: colours.panel
    implicitHeight: line.implicitHeight + 14
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: colours.border }

    Flow {
        id: line
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.leftMargin: 22; anchors.rightMargin: 20; anchors.topMargin: 6
        spacing: 8
        Repeater {
            model: page.search.tags
            delegate: Item {  // A line's height, the tag centred in it.
                width: tag.width
                height: 32
                AbstractButton {
                id: tag
                anchors.verticalCenter: parent.verticalCenter
                height: 30
                width: Math.min(tagText.implicitWidth + cross.implicitWidth + 28, line.width)
                hoverEnabled: true
                focusPolicy: Qt.NoFocus
                ToolTip.visible: hovered
                ToolTip.text: modelData.tooltip
                ToolTip.delay: 600
                background: Rectangle {
                    radius: 15
                    color: modelData.background
                    border.width: tag.hovered ? 1 : 0
                    border.color: modelData.colour
                }
                contentItem: RowLayout {
                    spacing: 6
                    Txt {
                        id: tagText
                        Layout.fillWidth: true
                        Layout.leftMargin: 10
                        text: modelData.label
                        color: modelData.colour
                        font.pixelSize: page.display.fontSize - 2
                        font.weight: Font.Medium
                    }
                    Txt {
                        id: cross
                        Layout.rightMargin: 10
                        text: "×"
                        color: modelData.colour
                        font.pixelSize: page.display.fontSize - 2
                        font.weight: Font.Medium
                    }
                }
                onClicked: page.search.removeTag(modelData.index)
                }
            }
        }
        Row {
            spacing: 8
            height: 32
            Txt {
                anchors.verticalCenter: parent.verticalCenter
                text: page.search.count
                visible: text !== ""
                leftPadding: 8; rightPadding: 8
                color: colours.muted
                font.pixelSize: page.display.fontSize - 2
            }
            Btn {
                anchors.verticalCenter: parent.verticalCenter
                text: "Enregistrer"
                small: true
                visible: page.search.canSave
                tip: "Garder cette recherche dans les collections : une règle, qui se remplit toute seule"
                onClicked: page.search.save()
            }
            Btn {
                anchors.verticalCenter: parent.verticalCenter
                text: "Tout effacer"
                small: true
                quiet: true
                onClicked: { strip.cleared(); page.search.clear() }
            }
        }
    }
}
