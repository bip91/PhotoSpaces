// A few things to fill in at once (presentation/preferences.Form): drawn from what Python says.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: dialog
    readonly property var form: page.preferences.form
    property var values: ({})
    property string wrong: ""
    function send() { wrong = page.preferences.submit(values); if (wrong === "") close() }

    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    focus: true
    closePolicy: Popup.CloseOnEscape
    padding: 24
    width: Math.min(720, parent.width - 40)
    background: Rectangle { color: colours.panel; radius: 14; border.color: colours.border_strong }
    Overlay.modal: Rectangle { color: "#55000000" }
    onAboutToShow: {
        const v = {}
        for (const f of form.fields) v[f.key] = f.value
        values = v; wrong = ""
    }

    contentItem: ColumnLayout {
        spacing: 12
        Txt { text: dialog.form.title || ""; font.pixelSize: page.display.fontSize + 3; font.weight: Font.Bold
              Layout.fillWidth: true; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        Flickable {  // Large text on a small screen: it scrolls, the buttons stay.
            id: scroll
            Layout.fillWidth: true
            implicitHeight: Math.min(filled.implicitHeight, dialog.parent.height - 240)
            contentHeight: filled.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: scroll.contentHeight > scroll.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
            ColumnLayout {
                id: filled
                width: scroll.width - (scroll.contentHeight > scroll.height ? 16 : 0)
                spacing: 12
                Repeater {
                    model: dialog.opened || dialog.visible ? dialog.form.fields : []
                    ColumnLayout {
                        id: field
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        spacing: 4
                        Txt { text: field.modelData.label; font.weight: Font.DemiBold }
                        TextField {
                            visible: field.modelData.choices.length === 0
                            Layout.fillWidth: true
                            font.family: "Inter"; font.pixelSize: page.display.fontSize
                            text: field.modelData.value
                            selectByMouse: true
                            leftPadding: 10
                            background: Rectangle {
                                radius: 8; color: colours.panel
                                border.width: parent.activeFocus ? 2 : 1
                                border.color: parent.activeFocus ? colours.accent : colours.border_strong
                                implicitHeight: 40
                            }
                            onTextEdited: dialog.values[field.modelData.key] = text
                            onAccepted: dialog.send()
                            Component.onCompleted: if (field.index === 0) forceActiveFocus()
                        }
                        Segmented {
                            visible: field.modelData.choices.length > 0
                            choices: field.modelData.choices
                            current: field.modelData.value
                            onPicked: (key) => { dialog.values[field.modelData.key] = key; current = key }
                        }
                        Txt { visible: field.modelData.hint !== ""; text: field.modelData.hint; color: colours.muted
                              font.pixelSize: page.display.fontSize - 2
                              Layout.fillWidth: true; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                    }
                }
            }
        }
        Txt { visible: dialog.wrong !== ""; text: dialog.wrong; color: colours.trash
              Layout.fillWidth: true; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            spacing: 10
            Btn { text: dialog.form.no || "Annuler"; onClicked: dialog.close() }
            Btn { text: dialog.form.yes || ""; primary: true; onClicked: dialog.send() }
        }
    }
}
