// Trial: the main page of the mockup (docs/maquette/Main.dc.html) in Qt Quick.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes

Window {
    id: win
    width: 1440
    height: 900
    visible: true
    title: "Photothèque"
    color: colours.background

    readonly property string font: "Inter"
    readonly property int body: 15        // Never under 15 px for the main text.
    readonly property int small: 13

    // -- small pieces -----------------------------------------------------------

    component Label2: Text {
        font.family: win.font
        font.pixelSize: win.body
        color: colours.text
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    component Button2: AbstractButton {
        id: b
        property bool primary: false
        property bool danger: false
        implicitHeight: 34
        implicitWidth: label.implicitWidth + 28
        hoverEnabled: true
        background: Rectangle {
            radius: 8
            color: b.primary ? (b.down ? colours.accent_dark : colours.accent)
                             : (b.down ? colours.accent_light : colours.panel)
            border.width: b.primary ? 0 : 1
            border.color: b.danger ? colours.trash : (b.hovered ? colours.accent : colours.border_strong)
            Behavior on border.color { ColorAnimation { duration: 120 } }
        }
        contentItem: Label2 {
            id: label
            text: b.text
            font.pixelSize: win.small + 1
            font.weight: b.primary || b.danger ? Font.DemiBold : Font.Medium
            color: b.primary ? "white" : (b.danger ? colours.trash_dark : colours.text)
            horizontalAlignment: Text.AlignHCenter
        }
    }

    // An action of the bottom bar: its icon, its word under it.
    component Tool: AbstractButton {
        id: t
        property string icon2
        property color tint: colours.text
        implicitWidth: Math.max(76, word.implicitWidth + 16)
        implicitHeight: 58
        hoverEnabled: true
        opacity: enabled ? 1 : 0.4
        background: Rectangle {
            radius: 8
            color: t.hovered ? colours.panel : "transparent"
            border.color: t.hovered ? colours.border_strong : "transparent"
        }
        contentItem: Column {
            spacing: 3
            Image {
                anchors.horizontalCenter: parent.horizontalCenter
                source: "image://icon/" + t.icon2 + "/" + t.tint
                sourceSize: Qt.size(26, 26)
                width: 26; height: 26
            }
            Label2 {
                id: word
                anchors.horizontalCenter: parent.horizontalCenter
                text: t.text
                font.pixelSize: win.small + 1
                font.weight: Font.Medium
                color: t.tint
            }
        }
    }

    component Loupe: Shape {
        width: 18; height: 18
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: colours.muted; strokeWidth: 2; fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: 7.5; centerY: 7.5; radiusX: 6; radiusY: 6; sweepAngle: 360 }
        }
        ShapePath {
            strokeColor: colours.muted; strokeWidth: 2; capStyle: ShapePath.RoundCap
            startX: 12; startY: 12
            PathLine { x: 17; y: 17 }
        }
    }

    // -- the page ---------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // The band across the top.
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 64
            color: colours.panel
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: colours.border }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 22; anchors.rightMargin: 20
                spacing: 12
                Label2 {
                    text: "Photothèque"
                    font.pixelSize: 18; font.weight: Font.Bold
                    Layout.preferredWidth: 238
                }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 42
                    radius: 10
                    color: colours.panel
                    border.width: search.activeFocus ? 2 : 1
                    border.color: search.activeFocus ? colours.accent : colours.border_strong
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12; anchors.rightMargin: 6
                        spacing: 8
                        Loupe {}
                        Rectangle {  // The view chosen on the left: the first tag.
                            radius: 13
                            color: colours.accent_light
                            Layout.preferredHeight: 28
                            Layout.preferredWidth: viewTag.implicitWidth + 22
                            visible: app.current !== "all"
                            Label2 {
                                id: viewTag
                                anchors.centerIn: parent
                                text: app.viewLabel
                                font.pixelSize: win.small + 1; font.weight: Font.DemiBold
                                color: colours.accent_dark
                            }
                        }
                        TextField {
                            id: search
                            Layout.fillWidth: true
                            font.family: win.font; font.pixelSize: win.body
                            color: colours.text
                            placeholderText: "Chercher : un nom, 2024, juillet 2024, vidéos…"
                            placeholderTextColor: colours.muted
                            background: null
                            onAccepted: app.search(text)
                        }
                        Button2 { text: "Filtres ▾"; implicitHeight: 30 }
                    }
                }
                Button2 { text: "Annuler" }
                Button2 { text: "Voir en grand"; primary: true; enabled: app.checkedCount > 0 }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // The column of views.
            Rectangle {
                Layout.preferredWidth: 260
                Layout.fillHeight: true
                color: colours.sidebar
                Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: colours.border }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    anchors.rightMargin: 13
                    spacing: 0
                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: app.column
                        delegate: viewLine
                        boundsBehavior: Flickable.StopAtBounds
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: colours.border }
                    Repeater { model: app.columnEnd; delegate: viewLine }
                    Item { height: 8 }
                    Button2 { text: "Ouvrir un dossier…"; Layout.fillWidth: true }
                }
            }

            // The photos.
            ListView {
                id: grid
                objectName: "grid"
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: app.rows
                reuseItems: true
                cacheBuffer: 800
                topMargin: 14; bottomMargin: 14
                leftMargin: 16; rightMargin: 16
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {
                    contentItem: Rectangle { implicitWidth: 8; radius: 4; color: colours.border_strong }
                }
                delegate: Loader {
                    width: grid.width - grid.leftMargin - grid.rightMargin
                    height: model.rowHeight
                    property var row: model
                    property int rowIndex: index
                    sourceComponent: model.kind === "day" ? dayHeader : tileRow
                }
                onWidthChanged: relayout.restart()
                Component.onCompleted: relayout.restart()
                Timer {
                    id: relayout
                    interval: 40
                    onTriggered: app.setWidth(grid.width - grid.leftMargin - grid.rightMargin)
                }

                // Measurement: scroll from top to bottom at benchSpeed px/s.
                property int benchSpeed: 0
                onBenchSpeedChanged: if (benchSpeed > 0) { contentY = originY - topMargin; scroller.running = true }
                FrameAnimation {
                    id: scroller
                    onTriggered: {
                        grid.contentY += grid.benchSpeed * frameTime
                        if (grid.atYEnd || grid.contentY > grid.originY + grid.contentHeight) {
                            running = false
                            app.benchDone()
                        }
                    }
                }
            }
        }

        // The bar across the bottom.
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 116
            color: colours.panel
            Rectangle { width: parent.width; height: 1; color: colours.border }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 22; anchors.rightMargin: 20
                anchors.topMargin: 12; anchors.bottomMargin: 10
                spacing: 20

                ColumnLayout {
                    Layout.preferredWidth: 238
                    Layout.alignment: Qt.AlignTop
                    spacing: 8
                    Label2 { text: app.checkedText; font.pixelSize: 16; font.weight: Font.Bold }
                    Label2 { text: "parmi " + app.shownCount + " affichées"; color: colours.muted; font.pixelSize: win.small + 1 }
                    RowLayout {
                        spacing: 6
                        Button2 { text: "Inverser"; implicitHeight: 30 }
                        Button2 { text: "Tout décocher"; implicitHeight: 30; enabled: app.checkedCount > 0; onClicked: app.clearChecks() }
                    }
                }
                Rectangle { Layout.fillHeight: true; width: 1; color: colours.border }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    RowLayout {
                        spacing: 8
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 38
                            radius: 10
                            color: colours.background
                            border.width: what.activeFocus ? 2 : 1
                            border.color: what.activeFocus ? colours.accent : colours.border
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 12; anchors.rightMargin: 8
                                Label2 { text: "›"; color: colours.accent; font.pixelSize: 20; font.weight: Font.Bold }
                                TextField {
                                    id: what
                                    Layout.fillWidth: true
                                    font.family: win.font; font.pixelSize: win.body
                                    placeholderText: "Que faire ? Tapez : album, corbeille, grand…"
                                    placeholderTextColor: colours.muted
                                    background: null
                                }
                                Label2 { text: "Ctrl K"; color: colours.muted; font.pixelSize: 12 }
                            }
                        }
                        Button2 { text: "Répéter"; implicitHeight: 38 }
                    }
                    RowLayout {
                        spacing: 4
                        Tool { text: "En grand"; icon2: "large"; enabled: app.checkedCount > 0 }
                        Tool { text: "Préférées"; icon2: "favorite"; enabled: app.checkedCount > 0 }
                        Tool { text: "Album ▾"; icon2: "album"; enabled: app.checkedCount > 0 }
                        Tool { text: "Autres ▾"; icon2: "dots" }
                        Item { Layout.fillWidth: true }
                        Tool { text: "Corbeille"; icon2: "trash"; tint: colours.trash_dark; enabled: app.checkedCount > 0 }
                    }
                }
            }
        }
    }

    // -- delegates ----------------------------------------------------------------

    Component {
        id: viewLine
        Item {
            width: ListView.view ? ListView.view.width : parent.width
            implicitHeight: modelData.kind === "section" ? 40 : 36
            height: implicitHeight
            Layout.fillWidth: true
            readonly property bool chosen: modelData.key !== "" && modelData.key === app.current

            Rectangle {
                anchors.fill: parent
                anchors.topMargin: 1; anchors.bottomMargin: 1
                radius: 8
                visible: modelData.kind === "entry"
                color: chosen ? colours.accent_light : (hover.hovered ? "#F0EEE9" : "transparent")
                border.width: modelData.emphasis ? 1 : 0
                border.color: "#9DB8F2"
            }
            HoverHandler { id: hover; enabled: modelData.kind === "entry" }
            TapHandler { enabled: modelData.kind === "entry"; onTapped: app.chooseView(modelData.key) }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10 + modelData.depth * 16
                anchors.rightMargin: 10
                spacing: 8
                Rectangle {
                    visible: modelData.emphasis
                    width: 10; height: 10; radius: 5
                    color: colours.accent
                }
                Label2 {
                    Layout.fillWidth: true
                    Layout.alignment: modelData.kind === "section" ? Qt.AlignBottom : Qt.AlignVCenter
                    Layout.bottomMargin: modelData.kind === "section" ? 6 : 0
                    text: modelData.kind === "section" ? modelData.label.toUpperCase() : modelData.label
                    font.pixelSize: modelData.kind === "section" ? 12 : win.body
                    font.weight: modelData.kind === "section" ? Font.Bold
                                 : (chosen || modelData.emphasis ? Font.DemiBold : Font.Normal)
                    font.letterSpacing: modelData.kind === "section" ? 0.8 : 0
                    color: modelData.kind === "section" ? colours.muted
                           : (chosen || modelData.emphasis ? colours.accent_dark : colours.text)
                }
                Label2 {
                    text: modelData.count
                    font.pixelSize: win.small
                    color: colours.muted
                }
            }
        }
    }

    Component {
        id: dayHeader
        Item {
            Rectangle {
                anchors.fill: parent
                anchors.bottomMargin: 12
                radius: 10
                color: colours.panel
                border.color: colours.border
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 16; anchors.rightMargin: 8
                    spacing: 10
                    Label2 { text: row.title; font.pixelSize: 16; font.weight: Font.Bold }
                    Label2 { text: row.count; color: colours.muted; font.pixelSize: win.small + 1; Layout.fillWidth: true }
                    Button2 { text: "Tout cocher"; implicitHeight: 30; onClicked: app.checkDay(rowIndex) }
                }
            }
        }
    }

    Component {
        id: tileRow
        Row {
            spacing: 12
            Repeater {
                model: row.tiles
                delegate: Item {
                    id: tile
                    width: modelData.w
                    height: modelData.h
                    readonly property bool checked: modelData.checked

                    Rectangle {
                        anchors.fill: parent
                        color: colours.tile
                        radius: 8
                    }
                    Image {
                        anchors.fill: parent
                        visible: modelData.photo
                        source: modelData.photo ? "image://thumb/" + modelData.id + "/" + app.viewLabel : ""
                        asynchronous: true
                        cache: true
                        fillMode: Image.PreserveAspectCrop
                        mipmap: true
                        opacity: status === Image.Ready ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 140 } }
                    }
                    Label2 {
                        visible: !modelData.photo
                        anchors.centerIn: parent
                        text: modelData.name.split(".").pop().toUpperCase()
                        font.pixelSize: 22; font.weight: Font.Bold
                        color: colours.muted
                    }
                    // Hover: the name, on a shade, never in the way of a click.
                    Rectangle {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                        height: 36
                        visible: tileHover.hovered
                        gradient: Gradient {
                            GradientStop { position: 0; color: "#00000000" }
                            GradientStop { position: 1; color: "#99000000" }
                        }
                        Label2 {
                            anchors.fill: parent
                            anchors.leftMargin: 10; anchors.rightMargin: 10
                            text: modelData.name
                            color: "white"; font.pixelSize: win.small
                        }
                    }
                    // Rounded corners: the page's colour over the photo's
                    // corners, cheaper than a mask.
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: -8
                        radius: 16
                        color: "transparent"
                        border.width: 8
                        border.color: colours.background
                    }
                    Rectangle {  // Checked: the blue frame.
                        anchors.fill: parent
                        radius: 8
                        color: "transparent"
                        border.width: tile.checked ? 3 : 0
                        border.color: colours.accent
                    }
                    // The round mark: one click checks or unchecks.
                    Rectangle {
                        id: mark
                        anchors.top: parent.top; anchors.right: parent.right
                        anchors.margins: 8
                        width: 28; height: 28; radius: 14
                        color: tile.checked ? colours.accent : (markHover.hovered ? "#F2FFFFFF" : "#B3FFFFFF")
                        border.width: tile.checked ? 2 : 1.5
                        border.color: tile.checked ? "white" : "#8C5F5F5A"
                        Behavior on color { ColorAnimation { duration: 100 } }
                        Shape {
                            anchors.fill: parent
                            visible: tile.checked
                            preferredRendererType: Shape.CurveRenderer
                            ShapePath {
                                strokeColor: "white"; strokeWidth: 2.5; fillColor: "transparent"
                                capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                                startX: 8; startY: 14.5
                                PathLine { x: 12.5; y: 19 }
                                PathLine { x: 20; y: 10 }
                            }
                        }
                        HoverHandler { id: markHover; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: app.toggle(modelData.id) }
                    }
                    HoverHandler { id: tileHover }
                }
            }
        }
    }
}
