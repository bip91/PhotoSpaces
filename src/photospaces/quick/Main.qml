// The main page (docs/maquette/Main.dc.html): a band across the top, the bar
// across the bottom, the column of views and the photos between them.
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: 1440
    height: 900
    minimumWidth: 1000
    minimumHeight: 600
    visible: true
    title: "PhotoSpaces"
    color: colours.frame
    font.family: theme.acts
    font.pixelSize: page.display.fontSize - 1

    Ground { anchors.fill: parent }
    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // -- the band across the top ------------------------------------------
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(64, search.implicitHeight + 20)
            color: "transparent"
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 22; anchors.rightMargin: 20
                spacing: 12
                Tabs { Layout.preferredWidth: column.width - 34 }  // Above the column of views.
                SearchBar {
                    id: search
                    Layout.fillWidth: true
                    Layout.minimumWidth: 270
                    suggestions: searchList
                }
                Btn {
                    id: undoButton
                    quiet: true
                    text: "Annuler"
                    enabled: page.canUndo
                    tip: page.undoTip
                    Accessible.name: "Annuler la dernière action"
                    onClicked: page.undo()
                }
                DisplayZone { Layout.leftMargin: 6 }
            }
        }

        // -- a wait that lasts: what is going on, in plain words ---------------
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 34
            visible: page.progress.shown
            color: colours.accent_light
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 22; anchors.rightMargin: 20
                spacing: 14
                Txt { text: page.progress.text; color: colours.muted; font.pixelSize: page.display.fontSize - 2 }
                ProgressBar {
                    Layout.fillWidth: true
                    from: 0; to: 1
                    value: Math.max(page.progress.value, 0)
                    indeterminate: page.progress.value < 0
                    palette.dark: colours.accent
                }
                Txt {
                    text: page.progress.value >= 0 ? Math.floor(page.progress.value * 100) + " %" : ""
                    color: colours.muted; font.pixelSize: page.display.fontSize - 2
                    Layout.preferredWidth: 48
                    horizontalAlignment: Text.AlignRight
                }
                Btn {  // A long look (the faces): what is found stays, the rest another time.
                    visible: page.progress.stoppable
                    small: true
                    text: "Arrêter"
                    tip: "Ce qui est déjà trouvé est gardé ; « Reconnaître les visages » reprendra plus tard"
                    onClicked: page.stopWork()
                }
            }
        }

        // -- the column of views and the photos --------------------------------
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            z: flap.angle > 0 && flap.angle < 90 ? 1 : 0  // The flap stands over the bands too.
            ViewsColumn {
                id: column
                // Wider with big letters, where the window has the room.
                Layout.preferredWidth: Math.max(264, Math.min(page.display.fontSize * 16.5, win.width * 0.19))
                Layout.fillHeight: true
            }
            Item {  // The page's displays, in the same place: « Grille | En grand | Carte ».
            id: displays
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.rightMargin: 10
            clip: true
            Corners { visible: theme.round > 0.5 }
            Ground { anchors.fill: parent; framing: false }
            StackLayout {
                anchors.fill: parent
                currentIndex: page.screen === "empty" ? 0 : (page.screen === "nothing" ? 1 : 2)
                Item {  // No folder yet.
                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 20
                        Txt {
                            Layout.alignment: Qt.AlignHCenter
                            horizontalAlignment: Text.AlignHCenter
                            text: "Pour commencer, choisissez le dossier où sont vos photos.\n"
                                  + "Elles restent où elles sont : rien n'est copié ni modifié."
                            font.pixelSize: page.display.fontSize + 1
                        }
                        Btn {
                            Layout.alignment: Qt.AlignHCenter
                            implicitHeight: 48
                            primary: true
                            text: "Ouvrir un dossier…"
                            onClicked: page.folders.ask()
                        }
                        Btn {
                            Layout.alignment: Qt.AlignHCenter
                            text: "Ou les copier d'un téléphone, d'une carte…"
                            onClicked: page.importing.ask()
                        }
                    }
                }
                Item {
                    Txt {
                        anchors.centerIn: parent
                        horizontalAlignment: Text.AlignHCenter
                        text: page.nothingText
                        color: colours.muted
                        font.pixelSize: page.display.fontSize + 1
                    }
                }
                PhotoGrid { id: grid }
            }
            BigView {  // « En grand »: the same view, a photo or a few at a time.
                id: bigView
                anchors.fill: parent
                onVisibleChanged: visible ? forceActiveFocus() : grid.forceActiveFocus()
            }
            MapView {  // « Carte »: the same view, by its places.
                anchors.fill: parent
                onVisibleChanged: visible ? forceActiveFocus() : grid.forceActiveFocus()
            }
            }
            Rectangle {  // The sheet folded, in the grid: a tab on the right edge opens it (or I).
                visible: !flap.flat && !page.retouch.shown && page.display.kind === "grid" && page.screen === "grid"
                Layout.preferredWidth: 30
                Layout.fillHeight: true
                color: sheetTab.containsMouse ? colours.accent_light : colours.panel
                radius: 12 * theme.round
                Layout.rightMargin: 10
                Txt {
                    anchors.centerIn: parent
                    width: 120
                    text: "‹  Fiche"
                    rotation: -90
                    elide: Text.ElideNone
                    horizontalAlignment: Text.AlignHCenter
                    color: sheetTab.containsMouse ? colours.accent_dark : colours.muted
                    font.pixelSize: page.display.fontSize - 2
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: sheetTab
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: page.sheet.toggle()
                }
                ToolTip.visible: sheetTab.containsMouse
                ToolTip.text: "La fiche de la photo courante : quand, où, qui, quoi (touche I)"
                ToolTip.delay: 600
            }
            Flap {  // « Fiche »: the current photo's facts (I); « Retouche »: its tools, always.
                id: flap
                wanted: page.sheet.shown || page.retouch.shown
                z: 1
                Layout.preferredWidth: room
                Layout.fillHeight: true
                SheetPanel { anchors.fill: parent; wanted: flap.wanted }
            }
        }

        BottomBar {
            id: bottom
            Layout.fillWidth: true
            suggestions: actionList
        }
    }

    PreferencesPage {  // « Réglages »: over the page, but the bar below.
        id: preferences
        z: 8
        anchors { left: parent.left; right: parent.right; top: parent.top }
        height: win.contentItem.height - bottom.height
        onVisibleChanged: visible ? forceActiveFocus() : grid.forceActiveFocus()
    }

    HelpPage {  // « Aide »: the same way.
        z: 8
        anchors { left: parent.left; right: parent.right; top: parent.top }
        height: win.contentItem.height - bottom.height
        onVisibleChanged: visible ? forceActiveFocus() : grid.forceActiveFocus()
    }

    // -- lists while typing, above everything ---------------------------------
    SuggestionList {
        id: searchList
        visible: page.suggestions.mode === "search" && count > 0
        z: 10
        // Worked out again when the layout moves the bar.
        readonly property point at: { search.x; search.width; win.width; win.height
                                      return search.mapToItem(win.contentItem, 0, search.height + 4) }
        x: at.x
        y: at.y
        width: Math.min(Math.max(search.width * 0.6, 440), search.width)
        onChosen: (i) => { search.input.text = page.suggestions.choose(i); search.input.forceActiveFocus() }
    }
    SuggestionList {
        id: actionList
        visible: page.suggestions.mode === "action" && count > 0
        z: 10
        readonly property point at: { bottom.y; bottom.width; win.width; height
                                      return bottom.actionInput.mapToItem(win.contentItem, -30, -height - 8) }
        x: at.x
        y: at.y
        readonly property bool request: bottom.actionInput.text.trim().startsWith("!")  // Sentences.
        width: request ? Math.min(760, win.width - at.x - 20) : 480
        onChosen: (i) => { bottom.actionInput.text = page.suggestions.choose(i) }
    }

    TutorialCard {  // « Premiers gestes »: over the page, without holding it.
        z: 7
        anchors.fill: parent
        places: ({ photos: displays, tidy: bottom.verbs["tidy"], search: search, undo: undoButton })
        bottomEdge: height - bottom.height
        rightEdge: displays.mapToItem(win.contentItem, displays.width, 0).x + 0 * (win.width + displays.width)
    }

    AssistantCard {  // What an outside assistant proposes; above the other one.
        z: 9
        a: page.proposals
        x: asked.x
        y: asked.visible ? asked.y - height - 10 : asked.bottomY - height
        width: asked.width
    }

    AssistantCard {  // What a request is about to do: waits for a yes.
        id: asked
        z: 9
        readonly property real bottomY: y + height
        readonly property point at: { bottom.y; bottom.width; win.width; height
                                      return bottom.actionInput.mapToItem(win.contentItem, -30, -height - 14) }
        x: at.x
        y: at.y
        width: Math.min(560, win.width - at.x - 20)
    }

    Rectangle {  // A word in passing: what was just done.
        visible: page.notice.text !== ""
        z: 30
        width: Math.min(said.implicitWidth + 40, win.width - 40)
        height: said.implicitHeight + 24
        radius: 10 * theme.round
        color: colours.text
        anchors.horizontalCenter: parent.horizontalCenter
        y: { bottom.y; win.height; height
             return bottom.mapToItem(win.contentItem, 0, -height - 16).y }
        Txt {
            id: said
            anchors.centerIn: parent
            width: Math.min(implicitWidth, win.width - 80)
            text: page.notice.text
            color: colours.panel
            wrapMode: Text.WordWrap
            elide: Text.ElideNone
        }
    }

    // -- the book: over everything, in this window --------------------------------
    Book {  // « Livre »: the same dark card, pages side by side.
        anchors.fill: parent
        z: 21
        onVisibleChanged: visible ? forceActiveFocus() : grid.forceActiveFocus()
    }


    // -- the slideshow: a window of its own, full screen --------------------------
    Slideshow { }

    // -- questions, folders, keys -----------------------------------------------
    AskDialog { id: ask }
    SendDialog { id: sendDialog }
    FormDialog { id: formDialog }
    FolderDialog {
        id: sendTo
        title: "Où copier les photos ?"
        onAccepted: page.sendWindow.toFolder(selectedFolder)
    }
    Connections {
        target: page.sendWindow
        function onOpened() { sendDialog.open() }
        function onChooseFolder() { sendTo.open() }
    }
    Connections {
        target: page.questions
        function onAsk(token, kind, title, text, detail, yes, no, value) {
            ask.ask(token, kind, title, text, detail, yes, no, value)
        }
    }
    Connections {
        target: page.folders
        function onDialog(start) { folders.currentFolder = start; folders.open() }
    }
    FolderDialog {
        id: settingFolder
        title: "Choisir un dossier"
        onAccepted: page.preferences.toFolder(selectedFolder)
    }
    Connections {
        target: page.preferences
        function onChooseFolder() { settingFolder.open() }
        function onFormChanged() { formDialog.open() }
    }
    FolderDialog {
        id: folders
        title: "Ouvrir un dossier de photos"
        onAccepted: page.folders.openUrl(selectedFolder.toString())
    }

    Shortcut { sequences: [StandardKey.Undo]; context: Qt.ApplicationShortcut; onActivated: page.undo() }
    Shortcut { sequences: [StandardKey.Redo]; context: Qt.ApplicationShortcut; onActivated: page.redo() }
    Shortcut { sequences: [StandardKey.Copy]; enabled: !page.book.shown && !page.aside; onActivated: page.copy() }
    Shortcut { sequences: [StandardKey.ZoomIn, "Ctrl+="]; onActivated: page.display.stepPhotoSize(1) }
    Shortcut { sequences: [StandardKey.ZoomOut]; onActivated: page.display.stepPhotoSize(-1) }
    Shortcut { sequences: [StandardKey.HelpContents]; context: Qt.ApplicationShortcut; onActivated: page.help.openHere() }
    Shortcut {
        sequence: "Ctrl+K"
        context: Qt.ApplicationShortcut
        onActivated: bottom.actionInput.forceActiveFocus()
    }
    Component.onCompleted: grid.forceActiveFocus()
}
