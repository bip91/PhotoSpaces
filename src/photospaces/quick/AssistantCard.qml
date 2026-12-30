// What a request (« ! », quick/assistant.py), or an outside assistant (quick/proposals.py), is about to do, on how many photos:
// nothing is done before « Oui ». Above the action line, over the grid.
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: card
    property var a: page.assistant
    visible: a.shown
    color: colours.panel
    radius: 12
    border.color: colours.accent
    border.width: 2
    height: content.implicitHeight + 32

    MouseArea { anchors.fill: parent; hoverEnabled: true }  // Not a click on the photo behind.
    ColumnLayout {
        id: content
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.margins: 16
        spacing: 8
        Txt {
            Layout.fillWidth: true
            text: card.a.text
            font.pixelSize: page.display.fontSize + 2
            font.weight: Font.Bold
            wrapMode: Text.Wrap
        }
        Txt {
            Layout.fillWidth: true
            visible: text !== ""
            text: card.a.detail
            color: colours.muted
            font.pixelSize: page.display.fontSize - 1
            wrapMode: Text.Wrap
        }
        RowLayout {
            Layout.topMargin: 4
            spacing: 10
            Btn { visible: card.a.yes !== ""; primary: true; text: card.a.yes; onClicked: card.a.accept() }
            Btn { visible: !!card.a.look_at; text: card.a.look_at || ""; onClicked: card.a.see() }
            Btn { text: card.a.yes !== "" ? "Non" : "Fermer"; onClicked: card.a.dismiss() }
        }
    }
}
