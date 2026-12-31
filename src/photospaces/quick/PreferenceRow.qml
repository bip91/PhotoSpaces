// One line of a card of « Réglages »: what it is, its value, what one can do. What does not
// fit beside the words goes under them (large text).
import QtQuick
import QtQuick.Layouts

Item {
    id: row
    required property var modelData
    required property int index
    property bool first: false
    readonly property bool narrow: controls.implicitWidth > width * 0.55
    implicitHeight: grid.implicitHeight + 24

    Rectangle { visible: !row.first; x: 1; width: parent.width - 2; height: 1; color: colours.border }
    GridLayout {
        id: grid
        x: 18; y: 12
        width: parent.width - 36
        columns: row.narrow ? 1 : 2
        columnSpacing: 16; rowSpacing: 8
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Txt {
                visible: row.modelData.title !== "" || row.modelData.value !== ""
                function plain(words) { return words.replace(/&/g, "&amp;").replace(/</g, "&lt;") }
                text: "<b>" + plain(row.modelData.title) + "</b> " + plain(row.modelData.value)
                textFormat: Text.StyledText
                Layout.fillWidth: true; wrapMode: Text.WordWrap; elide: Text.ElideNone
            }
            Txt {
                visible: row.modelData.detail !== ""
                text: row.modelData.detail
                color: colours.muted; font.pixelSize: page.display.fontSize - 2
                Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone
            }
        }
        RowLayout {
            id: controls
            Layout.alignment: row.narrow ? Qt.AlignLeft : Qt.AlignRight
            spacing: 10
            Repeater {
                model: row.modelData.controls
                Loader {
                    required property var modelData
                    sourceComponent: modelData.kind === "options" ? options : button
                    Component {
                        id: options
                        Segmented { choices: modelData.choices; current: modelData.current
                                    onPicked: (key) => page.preferences.pick(modelData.id, key) }
                    }
                    Component {
                        id: button
                        Btn { text: modelData.label; danger: modelData.danger; enabled: modelData.enabled
                              onClicked: page.preferences.press(modelData.id) }
                    }
                }
            }
        }
    }
}
