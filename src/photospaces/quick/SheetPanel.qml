// « Fiche » (docs/maquette/VueEnGrand.html): on the right, the current
// photo's facts, said and written here (a chip and its cross, « Ajouter… »,
// a proposal settled), on it alone; the other checked photos only
// mentioned. Python (quick/sheet.py) decides; this draws and passes clicks on.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: panel
    color: colours.panel
    border.width: theme.round > 0.5 ? 0 : 1; border.color: colours.border_strong
    radius: 12 * theme.round
    readonly property int inner: width - 36

    // Put away (Flap), it still says what it said, until it is gone.
    property bool wanted: true
    property bool retouching: false
    property var sections: []
    property string title: ""
    Binding { target: panel; property: "retouching"; value: page.retouch.shown; when: panel.wanted; restoreMode: Binding.RestoreNone }
    Binding { target: panel; property: "sections"; value: page.sheet.sections; when: panel.wanted; restoreMode: Binding.RestoreNone }
    Binding { target: panel; property: "title"; value: page.retouch.shown ? page.retouch.title : page.sheet.title
              when: panel.wanted; restoreMode: Binding.RestoreNone }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 1
        spacing: 0

        // -- its head: which photo; the other checked photos, mentioned -----------
        Column {
            Layout.fillWidth: true
            Layout.margins: 18
            Layout.bottomMargin: 10
            spacing: 8
            RowLayout {
                width: panel.inner
                spacing: 10
                Title { text: panel.retouching ? "Retouche" : "Fiche"; more: theme.titleMore / 2 }
                Told { text: panel.title; color: colours.muted; elide: Text.ElideMiddle; Layout.fillWidth: true }
                Link { visible: !panel.retouching; text: "Masquer"; onClicked: page.sheet.toggle() }
            }
            Rectangle {
                visible: page.sheet.others > 0 && !panel.retouching
                width: panel.inner
                height: others.implicitHeight + 20
                radius: 8 * theme.round
                color: colours.background
                Column {
                    id: others
                    x: 12; y: 10
                    width: parent.width - 24
                    spacing: 6
                    Txt { width: parent.width; text: page.sheet.othersText; wrapMode: Text.Wrap; elide: Text.ElideNone
                          font.pixelSize: page.display.fontSize - 2 }
                    Link {
                        id: writeLink
                        text: "Écrire sur les " + (page.sheet.others + 1) + "…"
                        onClicked: menu.show(page.sheet.writeMenu(), writeLink, false)
                    }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: colours.border }

        // -- « Retouche »: its own panel ------------------------------------------------
        RetouchPanel {
            visible: panel.retouching
            Layout.fillWidth: true
            Layout.fillHeight: true
        }

        // -- its facts, one section each ---------------------------------------------
        ScrollView {
            visible: !panel.retouching
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth
            Column {
                x: 18
                width: panel.inner
                topPadding: 4
                bottomPadding: 18
                spacing: 0
                Repeater {
                    model: panel.sections
                    delegate: Column {
                        id: section
                        required property var modelData
                        readonly property var s: modelData
                        function add() {
                            if (s.asks !== "") page.sheet.ask(s.asks)
                            else menu.show(page.sheet.addMenu(s.key), addLink, false)
                        }
                        readonly property bool empty: s.chips.length === 0 && s.maybe.length === 0 && s.faces.length === 0
                                                      && s.stars < 0 && s.words === "" && s.text === "" && s.sub === "" && s.key !== "file"
                        width: panel.inner
                        spacing: 4
                        topPadding: 20

                        // Its title, and how to add to it.
                        RowLayout {
                            width: parent.width
                            Txt {
                                text: s.title
                                color: s.key === "file" ? colours.accent : colours.text
                                font.pixelSize: page.display.fontSize - 1
                                font.weight: Font.DemiBold
                                Layout.fillWidth: s.key !== "file"
                                // The file: opened or closed; a section one can add to: its « Ajouter… ».
                                MouseArea { anchors.fill: parent; enabled: s.key === "file" || s.add !== ""
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: s.key === "file" ? page.sheet.toggleFile()
                                                       : section.add() }
                            }
                            Chevron { visible: s.key === "file"; way: s.open ? "down" : "right"; ink: colours.accent }
                            Item { visible: s.key === "file"; Layout.fillWidth: true }
                            Txt {  // Nothing said of it: on the same line, the title stays.
                                visible: section.empty && s.add === ""
                                text: "Rien encore"
                                color: colours.muted
                                font.pixelSize: page.display.fontSize - 2
                            }
                            Link {
                                id: addLink
                                visible: s.add !== ""
                                text: s.add
                                onClicked: section.add()
                            }
                        }

                        Txt { visible: s.text !== ""; tells: true; font.pixelSize: page.display.fontSize - 1 + theme.tellsMore; width: parent.width; text: s.text; wrapMode: Text.Wrap; elide: Text.ElideNone }
                        Txt { visible: s.sub !== ""; width: parent.width; text: s.sub; color: colours.muted
                              font.pixelSize: page.display.fontSize - 2; wrapMode: Text.Wrap; elide: Text.ElideNone }

                        Txt {  // What the person wrote, as she laid it out (Markdown).
                            visible: s.words !== ""
                            width: parent.width; text: s.words; textFormat: Text.MarkdownText
                            wrapMode: Text.Wrap; elide: Text.ElideNone
                            onLinkActivated: (link) => { if (/^https?:/i.test(link)) Qt.openUrlExternally(link) }
                        }

                        // Its facts: a chip each, its cross takes this photo out (nothing destroyed).
                        Flow {
                            visible: s.chips.length > 0
                            width: parent.width
                            spacing: 6
                            Repeater {
                                model: s.chips
                                Rectangle {
                                    height: chipRow.implicitHeight + 8
                                    width: Math.min(chipRow.implicitWidth + 20, panel.inner)
                                    radius: theme.round > 0.5 ? height / 2 : 8 * theme.round
                                    color: colours.accent_light
                                    MouseArea {  // A version, its original: shown.
                                        anchors.fill: parent
                                        enabled: !!modelData.go
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: page.sheet.goTo(modelData.id)
                                    }
                                    Row {
                                        id: chipRow
                                        anchors.centerIn: parent
                                        spacing: 6
                                        Told { text: modelData.text; color: colours.accent_dark; font.weight: Font.Medium
                                              font.pixelSize: page.display.fontSize - 2
                                              width: Math.min(implicitWidth, panel.inner - 52) }
                                        Txt {
                                            visible: !modelData.go
                                            text: "×"; color: colours.accent_dark
                                            font.pixelSize: page.display.fontSize - 2
                                            MouseArea { anchors.fill: parent; anchors.margins: -6
                                                        cursorShape: Qt.PointingHandCursor
                                                        onClicked: page.sheet.remove(s.key, modelData.id) }
                                        }
                                    }
                                }
                            }
                        }
                        // What is proposed: settled here.
                        Repeater {
                            model: s.maybe
                            Loader {
                                id: hint
                                width: section.width
                                height: maybeRow.implicitHeight + 12
                                source: "pieces/" + theme.hint + ".qml"
                                GridLayout {  // With big letters, its buttons under its name.
                                    id: maybeRow
                                    readonly property bool narrow: page.display.fontSize > 18
                                    columns: narrow ? 2 : 3
                                    anchors.fill: parent
                                    anchors.leftMargin: 12; anchors.rightMargin: 6
                                    z: 1
                                    columnSpacing: 6; rowSpacing: 4
                                    // Its name whole, on more lines if it must; cut only beyond.
                                    Told { Layout.fillWidth: true; Layout.columnSpan: maybeRow.narrow ? 2 : 1; text: "Peut-être : " + modelData.text; font.italic: theme.titleItalic
                                          wrapMode: Text.Wrap; maximumLineCount: 3; tells: true; font.pixelSize: page.display.fontSize - 2 + theme.tellsMore }
                                    Btn { small: true; text: "C'est cela"; onClicked: page.sheet.settle(modelData.id, true) }
                                    Btn { small: true; text: "Pas cela"; onClicked: page.sheet.settle(modelData.id, false) }
                                }
                            }
                        }

                        // Who is on it: the faces named, those to name.
                        Flow {
                            visible: s.faces.length > 0
                            width: parent.width
                            spacing: 10
                            Repeater {
                                model: s.faces
                                Column {
                                    width: 76
                                    spacing: 4
                                    Rectangle {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        width: 56; height: 56; radius: 28
                                        clip: true  // The ring below stays off the title above.
                                        color: colours.tile
                                        border.width: modelData.unnamed ? 2 : 0
                                        border.color: colours.warning_text
                                        Txt {  // Until its picture comes; its disk away, it does not.
                                            anchors.centerIn: parent
                                            text: modelData.unnamed ? "?" : modelData.name.charAt(0)
                                            tells: true; color: colours.muted
                                            font.pixelSize: 24
                                        }
                                        Image {
                                            anchors.fill: parent; anchors.margins: modelData.unnamed ? 3 : 0
                                            source: modelData.image
                                            visible: modelData.image !== ""
                                            fillMode: Image.PreserveAspectCrop
                                            sourceSize: Qt.size(112, 112)
                                            asynchronous: true
                                        }
                                        // Round: the panel's colour over the corners.
                                        Rectangle { anchors.fill: parent; anchors.margins: -14; radius: 42
                                                    color: "transparent"; border.width: 14; border.color: colours.panel }
                                        MouseArea {  // The bar's « Nommer ▾ », on this face alone.
                                            id: faceArea
                                            anchors.fill: parent
                                            enabled: modelData.id >= 0  // Said without a face found: nothing to name.
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: menu.show(page.sheet.faceMenu(modelData.id), faceArea, false)
                                        }
                                    }
                                    Told {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: modelData.name; width: Math.min(implicitWidth, 76)
                                        font.pixelSize: page.display.fontSize - 3
                                        color: modelData.unnamed ? colours.warning_text : colours.text
                                        font.weight: modelData.unnamed ? Font.DemiBold : Font.Normal
                                        font.italic: modelData.recognised  // Recognised, not said by the person.
                                    }
                                }
                            }
                        }

                        // Its stars: a click gives that many; on the ones it has, none.
                        Row {
                            visible: s.stars >= 0
                            spacing: 4
                            Repeater {
                                model: 3
                                Image {
                                    required property int index
                                    source: "image://icon/star/" + (index < s.stars ? colours.star : colours.border_strong)
                                    sourceSize: Qt.size(52, 52)
                                    width: 26; height: 26
                                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                                onClicked: page.sheet.setStars(index + 1) }
                                }
                            }
                        }

                        // The file's properties, when unfolded.
                        Repeater {
                            model: s.rows
                            Row {
                                spacing: 10
                                topPadding: modelData.heading ? 6 : 0
                                Txt { visible: !modelData.heading; width: modelData.label ? 110 : 0; text: modelData.label
                                      color: colours.muted; wrapMode: Text.Wrap; elide: Text.ElideNone
                                      font.pixelSize: page.display.fontSize - 2 }
                                Txt { width: modelData.heading || !modelData.label ? panel.inner : panel.inner - 120
                                      text: modelData.value; wrapMode: Text.Wrap; elide: Text.ElideNone
                                      font.pixelSize: page.display.fontSize - 2
                                      font.weight: modelData.heading ? Font.Bold : Font.Normal }
                            }
                        }
                    }
                }
            }
        }
    }
    MenuPopup { id: menu; menuWidth: 320; alignRight: true }

    // A word to click, in the accent's colour.
    component Link: Txt {
        signal clicked()
        color: colours.accent
        font.weight: Font.Medium
        font.pixelSize: page.display.fontSize - 2
        MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor
                    onClicked: parent.clicked() }
    }
}
