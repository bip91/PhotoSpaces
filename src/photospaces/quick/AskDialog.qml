// A question from the page: a name to give, a yes or no, or a message.
// Its buttons say what they do; nothing closes by a cross.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: dialog
    property int token: 0
    property string kind: "message"
    property string title_
    property string text_
    property string detail
    property string yes
    property string no

    function ask(t, k, title, text, d, y, n, value) {
        token = t; kind = k; title_ = title; text_ = text; detail = d; yes = y; no = n
        name.text = value
        open()
        // A destructive question waits on the safe answer.
        if (kind === "name") { name.forceActiveFocus(); name.selectAll() }
        else if (kind === "confirm") noButton.forceActiveFocus()
        else okButton.forceActiveFocus()
    }

    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    onClosed: if (token) { const t = token; token = 0; page.questions.answer(t, false, "") }
    padding: 24
    width: Math.min(520, parent.width - 40)
    background: Rectangle { color: colours.panel; radius: 14; border.color: colours.border_strong }
    Overlay.modal: Rectangle { color: "#55000000" }

    contentItem: ColumnLayout {
        spacing: 12
        Txt { text: dialog.title_; font.pixelSize: page.display.fontSize + 2; font.weight: Font.Bold
              Layout.fillWidth: true }
        Txt { text: dialog.text_; wrapMode: Text.WordWrap; Layout.fillWidth: true; elide: Text.ElideNone }
        Txt {
            text: dialog.detail; visible: text !== ""; wrapMode: Text.WordWrap; elide: Text.ElideNone
            color: colours.muted; Layout.fillWidth: true
        }
        TextField {
            id: name
            visible: dialog.kind === "name"
            Layout.fillWidth: true
            font.family: "Inter"; font.pixelSize: page.display.fontSize - 1
            selectByMouse: true
            background: Rectangle {
                radius: 8; color: colours.panel
                border.width: name.activeFocus ? 2 : 1
                border.color: name.activeFocus ? colours.accent : colours.border_strong
                implicitHeight: 40
            }
            leftPadding: 10
            onAccepted: if (text.trim() !== "") { const t = dialog.token; dialog.token = 0; dialog.close(); page.questions.answer(t, true, text) }
        }
        RowLayout {
            Layout.topMargin: 8
            Layout.alignment: Qt.AlignRight
            spacing: 10
            Btn {
                id: noButton
                visible: dialog.no !== ""
                text: dialog.no
                onClicked: dialog.close()
                Keys.onReturnPressed: clicked()
            }
            Btn {
                id: okButton
                text: dialog.yes
                primary: dialog.kind !== "confirm"
                danger: dialog.kind === "confirm"
                enabled: dialog.kind !== "name" || name.text.trim() !== ""
                onClicked: { const t = dialog.token; dialog.token = 0; dialog.close(); page.questions.answer(t, true, name.text) }
                Keys.onReturnPressed: clicked()
            }
        }
    }
}
