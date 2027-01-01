// The photos: a list of rows (a day's card, or a row of justified tiles).
// Only the visible rows exist; keys and clicks go to page.rows (Python).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ListView {
    id: grid
    objectName: "grid"
    model: page.rows
    clip: true
    reuseItems: true
    cacheBuffer: 800
    focus: true
    keyNavigationEnabled: false  // Python moves the current photo.
    topMargin: 0; bottomMargin: 14
    leftMargin: 16; rightMargin: 16
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar {}
    // Where each row was on screen before the rows changed (Python says which one stays: held()).
    property var places: ({})
    readonly property int topOfView: headerItem ? headerItem.height : 0
    readonly property int rowsWidth: width - leftMargin - rightMargin

    delegate: Loader {
        width: grid.rowsWidth
        height: model.rowHeight || 0
        property var row: model
        property int rowIndex: index
        sourceComponent: model.kind === "day" ? dayCard : model.kind === "cells" ? cellRow : tileRow
    }

    // « Les meilleures »: the way back, above the grid, only when one went down.
    header: Item {
        width: grid.rowsWidth
        height: page.drill.path.length ? 52 : 0
        visible: height > 0
        z: 2
        Rectangle { anchors.fill: parent; anchors.bottomMargin: 6; color: colours.background }
        Row {
            spacing: 8
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -3
            Repeater {
                model: page.drill.path
                Row {
                    spacing: 8
                    readonly property bool last: index === page.drill.path.length - 1
                    Txt { visible: index > 0; text: "›"; color: colours.muted; anchors.verticalCenter: parent.verticalCenter }
                    Btn {
                        visible: !last
                        small: true
                        glyph: index === 0 ? "chevron_left" : ""
                        text: modelData
                        quiet: index > 0
                        onClicked: page.drill.back(index)
                    }
                    Txt {
                        visible: last
                        text: modelData
                        font.weight: Font.Bold
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
            }
        }
    }
    headerPositioning: ListView.OverlayHeader

    Component {
        id: dayCard
        Item {
            Item {  // On the page itself: the photos are what is framed.
                anchors.fill: parent
                anchors.bottomMargin: 6
                Repeater {  // The lines under it, the second lighter.
                    model: theme.rules
                    Rectangle {
                        y: parent.height - 3 * (theme.rules - 1 - index); width: parent.width
                        height: theme.rules > 1 && index === 0 ? 2 : 1
                        color: colours.rule; opacity: 0.5
                    }
                }
                RowLayout {
                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                    anchors.bottomMargin: 4 * theme.rules
                    anchors.leftMargin: 2
                    spacing: 10
                    // The title: a click shows only this group's photos.
                    Title {
                        text: row ? row.title : ""
                        Image {  // A stroke of the brush under it.
                            visible: theme.wash !== ""
                            source: theme.wash !== "" ? theme.pieces + theme.wash : ""
                            z: -1
                            x: -12; y: parent.height * 0.5; width: parent.width + 34; height: parent.height * 0.52
                        }
                        font.underline: titleArea.containsMouse
                        // Cut before the buttons go out of the page (faces, the sheet open).
                        Layout.fillWidth: true
                        Layout.minimumWidth: 60; Layout.maximumWidth: Math.ceil(implicitWidth)
                        MouseArea {
                            id: titleArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: page.showGroup(rowIndex)
                        }
                        ToolTip.visible: titleArea.containsMouse
                        ToolTip.text: "Ne montrer que ces photos"
                        ToolTip.delay: 600
                    }
                    Txt {
                        text: row ? row.count : ""
                        color: colours.muted
                        font.pixelSize: page.display.fontSize - 2
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                    }
                    Repeater {  // « C'est Lucie », « Pas Lucie », « Non identifiés »: all of the band.
                        model: row && row.verbs || []
                        Btn {
                            small: true
                            text: modelData
                            tip: "Toute la bande : " + row.count
                            onClicked: page.checks.sayOfDay(rowIndex, index)
                        }
                    }
                    Btn {
                        // Its photos are checkable (« Les meilleures »: cells, not photos).
                        visible: page.actions.item("check_all").shown && !page.display.summary
                        small: true
                        quiet: true
                        text: row && row.dayChecked ? "Tout décocher" : "Tout cocher"
                        glyph: row && row.dayChecked ? "uncheck_all" : "check_all"
                        onClicked: page.checks.toggleDay(rowIndex)
                    }
                }
            }
        }
    }

    Component {
        id: tileRow
        Row {
            spacing: 12
            Repeater {
                model: row ? row.tiles : []
                delegate: Tile {
                    t: modelData
                    onFocusGrid: grid.forceActiveFocus()
                    onMenu: (i, anchor) => tileMenu.show(page.actions.photoMenu(i), anchor, false)
                }
            }
        }
    }

    Component {
        id: cellRow
        Row {
            spacing: 12
            Repeater {
                model: row ? row.tiles : []
                delegate: Cell {
                    t: modelData
                    onFocusGrid: grid.forceActiveFocus()
                    onMenu: (i, anchor) => tileMenu.show(page.episodes.menu(i), anchor, false)
                }
            }
        }
    }

    MenuPopup { id: tileMenu; menuWidth: 320 }  // « … » of the current photo: one for all.

    // Ctrl + wheel: bigger or smaller photos.
    WheelHandler {
        acceptedModifiers: Qt.ControlModifier
        onWheel: (event) => page.display.stepPhotoSize(event.angleDelta.y > 0 ? 1 : -1)
    }

    // -- keys: Python decides --------------------------------------------------
    Keys.onPressed: (event) => {
        if (event.key === Qt.Key_Escape && !event.modifiers && page.drill.up()) {  // Back up the path.
            event.accepted = true
            return
        }
        if (event.matches(StandardKey.SelectAll)) {
            page.rows.selectAll()
            event.accepted = true
            return
        }
        if (event.key === Qt.Key_I && !event.modifiers) {  // « Fiche ».
            page.sheet.toggle()
            event.accepted = true
            return
        }
        if (event.key === Qt.Key_R && !event.modifiers) {  // « Retoucher »: large, the panel « Retouche ».
            page.retouch.open()
            event.accepted = true
            return
        }
        const pageRows = Math.max(1, Math.floor(height / 200))
        event.accepted = page.rows.key(event.key, event.modifiers, pageRows)
    }
    Keys.onReleased: (event) => page.rows.keyReleased(event.key)

    Connections {
        target: page.rows
        function onCurrentRowChanged(row) { grid.bring(row) }
        function onModelAboutToBeReset() {
            const places = {}
            for (const item of grid.contentItem.children)
                if (item.rowIndex !== undefined && item.visible) places[item.rowIndex] = item.y - grid.contentY
            grid.places = places
        }
    }
    Connections {
        target: page
        function onGridReset(keep) {
            const row = page.rows.rowOf(page.rows.currentElement())
            const held = keep ? page.rows.held() : []
            if (held.length && grid.places[held[0]] !== undefined) {  // The screen stays where it was.
                grid.positionViewAtIndex(held[1], ListView.Beginning)
                grid.contentY += grid.topOfView - grid.places[held[0]]
                grid.returnToBounds()
                if (held[2]) grid.bring(held[1])  // Another band's photos there: their title too.
                grid.tellSeen()
                return
            }
            if (keep && row >= 0) grid.bring(row)
            else grid.toBeginning()
        }
    }

    // A row into sight, with the title of its band if it is the first under it.
    function bring(row) {
        positionViewAtIndex(row, ListView.Contain)
        const head = page.rows.headOf(row)
        if (head === 0) toBeginning()
        else if (head !== row) positionViewAtIndex(head, ListView.Contain)
    }
    // positionViewAtBeginning leaves the margin above out of sight.
    function toBeginning() {
        positionViewAtBeginning()
        contentY = originY - topMargin
    }

    // The rows on screen: their thumbnails are made first (quick/providers.ThumbMaker).
    function tellSeen() {
        const first = indexAt(20, contentY + 1), last = indexAt(20, contentY + height - 1)
        page.rows.seen(first < 0 ? 0 : first, last < 0 ? count - 1 : last)
    }
    onContentYChanged: tellSeen()
    onHeightChanged: tellSeen()
    onCountChanged: tellSeen()

    // -- width: the rows are justified again, the top photo stays on top ------
    // Behind another display (« En grand », its sheet narrows the grid) nothing is laid
    // out again: back to the grid, it is as it was left.
    readonly property bool covered: page.display.kind !== "grid"
    onCoveredChanged: if (!covered) relayout.restart()
    onWidthChanged: relayout.restart()
    Component.onCompleted: relayout.restart()
    Timer {
        id: relayout
        interval: 40
        onTriggered: {
            if (grid.covered && grid.count > 0) return
            const at = grid.indexAt(20, grid.contentY + grid.topMargin + 20)
            const top = page.rows.firstElementOfRow(at)
            if (page.rows.relayout(grid.rowsWidth) && top >= 0) {
                const first = page.rows.headOf(page.rows.rowOf(top))  // With its band's title.
                if (first === 0) grid.toBeginning()
                else grid.positionViewAtIndex(first, ListView.Beginning)
            }
        }
    }

    // Measurement (--bench): scroll from top to bottom at benchSpeed px/s.
    property int benchSpeed: 0
    onBenchSpeedChanged: if (benchSpeed > 0) { positionViewAtBeginning(); scroller.running = true }
    FrameAnimation {
        id: scroller
        onTriggered: {
            grid.contentY += grid.benchSpeed * frameTime
            if (grid.atYEnd) { running = false; page.benchDone() }
        }
    }
    // Or by jumps (--jump N): N screens every quarter of a second, as the scroll bar
    // dragged or Page Down held; the last photos given 2 s to come.
    property int benchJump: 0
    onBenchJumpChanged: if (benchJump > 0) { positionViewAtBeginning(); jumper.running = true }
    Timer {
        id: jumper
        interval: 250; repeat: true
        onTriggered: {
            const before = grid.contentY
            grid.contentY = Math.min(before + grid.height * grid.benchJump,
                                     grid.originY + grid.contentHeight + grid.bottomMargin - grid.height)
            if (grid.contentY <= before) { running = false; settle.start() }  // At the end.
        }
    }
    Timer { id: settle; interval: 2000; onTriggered: page.benchDone() }
}
