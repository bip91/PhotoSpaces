// Before photos go to a folder, a key, a zip, an online account: their name, their size, what leaves.
// All it says comes from Python (quick/sendwindow.py).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: dialog
    readonly property var w: page.sendWindow
    function go() { const n = name.text; close(); w.accept(n) }

    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    padding: 24
    width: Math.min(640, parent.width - 40)
    background: Rectangle { color: colours.panel; radius: 14; border.color: colours.border_strong }
    Overlay.modal: Rectangle { color: "#55000000" }
    onOpened: { list.visible = false; name.text = w.name; password.text = ""; name.forceActiveFocus(); name.selectAll() }

    contentItem: ColumnLayout {
        spacing: 14
        Txt { text: dialog.w.title; font.pixelSize: page.display.fontSize + 3; font.weight: Font.Bold
              Layout.fillWidth: true; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        GridLayout {
            columns: 2; columnSpacing: 16; rowSpacing: 12
            Layout.fillWidth: true
            Txt { text: "Nom"; font.weight: Font.DemiBold }
            TextField {
                id: name
                Layout.fillWidth: true
                font.family: "Inter"; font.pixelSize: page.display.fontSize
                selectByMouse: true
                leftPadding: 10
                background: Rectangle {
                    radius: 8; color: colours.panel
                    border.width: name.activeFocus ? 2 : 1
                    border.color: name.activeFocus ? colours.accent : colours.border_strong
                    implicitHeight: 40
                }
                onAccepted: dialog.go()
            }
            Txt { text: "Taille"; font.weight: Font.DemiBold }
            Segmented { choices: dialog.w.sizes; current: dialog.w.size; onPicked: (key) => dialog.w.setSize(key) }
            Item { implicitWidth: 1; implicitHeight: 1 }
            Txt { text: dialog.w.weight; color: colours.muted; Layout.fillWidth: true
                  wrapMode: Text.WordWrap; elide: Text.ElideNone }
            Txt { visible: dialog.w.place !== ""; text: "Dans"; font.weight: Font.DemiBold }
            RowLayout {
                visible: dialog.w.place !== ""
                Layout.fillWidth: true
                Txt { text: dialog.w.place; Layout.fillWidth: true; elide: Text.ElideMiddle }
                Btn { small: true; text: "Changer…"; onClicked: { dialog.w.change() } }
            }
            Txt { visible: dialog.w.online; text: "Lien valable"; font.weight: Font.DemiBold }
            Segmented { visible: dialog.w.online; choices: dialog.w.lastings; current: dialog.w.lasting
                        onPicked: (key) => dialog.w.setLasting(key) }
            Txt { visible: dialog.w.online; text: "Mot de passe"; font.weight: Font.DemiBold }
            TextField {
                id: password
                visible: dialog.w.online
                Layout.fillWidth: true
                font.family: "Inter"; font.pixelSize: page.display.fontSize
                placeholderText: "Facultatif : dix lettres ou plus, à donner à part"
                leftPadding: 10
                background: Rectangle {
                    radius: 8; color: colours.panel
                    border.width: password.activeFocus ? 2 : 1
                    border.color: password.activeFocus ? colours.accent : colours.border_strong
                    implicitHeight: 40
                }
                onTextChanged: dialog.w.setPassword(text)
                onAccepted: dialog.go()
            }
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: says.implicitHeight + 24
            radius: 10
            color: colours.background
            ColumnLayout {
                id: says
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
                spacing: 6
                Txt { text: "<b>Partent :</b> les photos comme vous les voyez, retouches comprises."
                      textFormat: Text.StyledText
                      Layout.fillWidth: true; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                Txt { text: "<b>Rien d'autre :</b> ni lieu, ni noms, ni date, ni commentaire."
                      textFormat: Text.StyledText
                      Layout.fillWidth: true; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                Txt { text: dialog.w.where; color: colours.muted
                      Layout.fillWidth: true; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                RowLayout {
                    visible: dialog.w.aside !== ""
                    Layout.fillWidth: true
                    Txt { text: dialog.w.aside; color: colours.trash; Layout.fillWidth: true
                          wrapMode: Text.WordWrap; elide: Text.ElideNone }
                    Btn { small: true; quiet: true; text: list.visible ? "Cacher" : "Voir lesquels"
                          onClicked: list.visible = !list.visible }
                }
                Txt { id: list; visible: false; text: dialog.w.left.join("\n"); color: colours.muted
                      Layout.fillWidth: true; wrapMode: Text.WordWrap; elide: Text.ElideNone }
            }
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            spacing: 10
            Btn { text: "Annuler"; onClicked: dialog.close() }
            Btn { text: dialog.w.go; primary: true; onClicked: dialog.go() }
        }
    }
}
