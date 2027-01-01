// « Aide »: the manual, drawn block by block, and « À propos » (quick/help.py).
import QtQuick

SidePage {
    id: help
    p: page.help
    heading: "Aide"
    undoes: false
    placeholder: "Chercher dans l'aide : album, corbeille, téléphone…"
    readonly property real textWidth: Math.min(contentWidth, page.display.fontSize * 46)  // Lines one can read.
    Connections { target: help.p; function onMoved() { help.view.contentY = 0 } }

    component Said: Txt {
        textFormat: Text.MarkdownText
        wrapMode: Text.WordWrap
        elide: Text.ElideNone
        lineHeight: 1.25
        linkColor: colours.accent
        font.pixelSize: page.display.fontSize
        onLinkActivated: (link) => help.p.follow(link)
        HoverHandler { enabled: parent.hoveredLink !== ""; cursorShape: Qt.PointingHandCursor }
    }

    Repeater {
        model: help.p.content
        Column {
            id: section
            required property var modelData
            width: help.contentWidth
            spacing: 10
            Txt {
                visible: text !== ""
                topPadding: 14
                width: help.textWidth
                wrapMode: Text.WordWrap
                text: section.modelData.title
                tells: true; font.pixelSize: page.display.fontSize + 2; font.weight: theme.titleBold ? Font.Bold : Font.Normal
            }
            Repeater {
                model: section.modelData.blocks
                Loader {
                    required property var modelData
                    property var block: modelData
                    sourceComponent: ({ title: title, note: note, image: picture, table: table })[modelData.kind] || words
                }
            }
        }
    }

    Component { id: words; Said { text: block.text; width: help.textWidth } }
    Component { id: title; Txt { text: block.text; topPadding: 6; font.weight: Font.DemiBold; font.pixelSize: page.display.fontSize } }
    Component {
        id: note
        Rectangle {
            width: help.textWidth; height: said.height + 24
            radius: 10 * theme.round
            color: colours.accent_light
            Said { id: said; x: 16; y: 12; width: parent.width - 32; text: block.text }
        }
    }
    Component {
        id: picture
        Image {
            source: block.image
            width: Math.min(help.contentWidth, implicitWidth)
            fillMode: Image.PreserveAspectFit
            height: implicitWidth > 0 ? implicitHeight * width / implicitWidth : 0
            asynchronous: true
            mipmap: true
            Accessible.role: Accessible.Graphic
            Accessible.name: block.text
        }
    }
    Component {
        id: table
        Rectangle {
            id: frame
            readonly property int columns: block.rows.length > 0 ? block.rows[0].length : 1
            width: help.textWidth; height: rows.height
            radius: 12 * theme.round
            color: colours.panel
            border.color: colours.border
            Column {
                id: rows
                width: parent.width
                Repeater {
                    model: block.rows
                    Item {
                        id: row
                        required property var modelData
                        required property int index
                        width: rows.width; height: cells.height + 18
                        Rectangle { visible: row.index > 0; width: parent.width; height: 1; color: colours.border }
                        Row {
                            id: cells
                            x: 16; y: 9
                            spacing: 14
                            Repeater {
                                model: row.modelData
                                Said {
                                    required property string modelData
                                    required property int index
                                    // The first column says what it is about: narrower where there are two.
                                    readonly property real room: row.width - 32 - 14 * (frame.columns - 1)
                                    width: frame.columns === 2 ? room * (index === 0 ? 0.38 : 0.62) : room / frame.columns
                                    text: row.index === 0 && modelData !== "" ? "**" + modelData + "**" : modelData
                                    font.pixelSize: page.display.fontSize - 1
                                    wrapMode: Text.Wrap
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
