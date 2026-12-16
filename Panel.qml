import QtQuick
import QtQuick.Controls.Basic
import org.kde.layershell as LayerShell

Window {
    id: root

    required property var look      // colors and sizes, shared by both panels
    required property var contents  // {name: {rows, message}}
    required property var order     // open panels, oldest first
    property bool started: false

    readonly property real singleHeight: Math.round(height * look.height)
    readonly property real pairHeight: Math.min(singleHeight, Math.floor(height / 2) - 6)
    readonly property var areas: order.map((name, slot) => ({ y: restingY(slot), height: restingHeight() }))

    // One panel sits in the center. Two share the edge, the older one on top.
    function restingHeight() { return order.length === 2 ? pairHeight : singleHeight }
    function restingY(slot) {
        if (order.length !== 2)
            return Math.round((height - singleHeight) / 2)
        return Math.round((height / 2 - pairHeight) / 2 + slot * height / 2)
    }
    function quitIfEmpty() {
        if (order.length === 0 && system.hidden && terminal.hidden)
            Qt.quit()
    }

    // The window is a see-through strip. The panels move around inside it.
    width: Math.round(Screen.width * look.width)
    height: Screen.height
    color: "transparent"
    title: "Keybinds"
    visible: true

    // Right edge, above everything, never focused.
    LayerShell.Window.anchors: LayerShell.Window.AnchorRight
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.scope: "keybind-panel"

    // Wait for the first frame so the whole slide is visible.
    onFrameSwapped: if (!started) { started = true; system.move(); terminal.move() }
    onOrderChanged: if (started) { system.move(); terminal.move() }

    KeybindPanel { id: system; name: "system" }
    KeybindPanel { id: terminal; name: "terminal" }

    component KeybindPanel: Rectangle {
        id: panel

        required property string name
        readonly property var rows: root.contents[name]?.rows ?? []
        readonly property string message: root.contents[name]?.message ?? ""
        property bool hidden: true

        width: root.width
        x: root.width
        visible: !hidden
        topLeftRadius: 12
        bottomLeftRadius: 12
        color: Qt.alpha(root.look.background, root.look.opacity)

        function move() {
            const slot = root.order.indexOf(name)
            if (slot < 0) {
                if (hidden)
                    return
                slideX.to = root.width
                slideY.to = y
                slideHeight.to = height
            } else {
                if (hidden) {  // always enter from the middle of the right edge
                    x = root.width
                    y = Math.round((root.height - root.singleHeight) / 2)
                    height = root.singleHeight
                    hidden = false
                }
                slideX.to = 0
                slideY.to = root.restingY(slot)
                slideHeight.to = root.restingHeight()
            }
            slide.restart()
        }

        ParallelAnimation {
            id: slide
            NumberAnimation { id: slideX; target: panel; property: "x"; duration: root.look.slide_ms; easing.type: Easing.OutCubic }
            NumberAnimation { id: slideY; target: panel; property: "y"; duration: root.look.slide_ms; easing.type: Easing.OutCubic }
            NumberAnimation { id: slideHeight; target: panel; property: "height"; duration: root.look.slide_ms; easing.type: Easing.OutCubic }
            onFinished: {
                if (root.order.indexOf(panel.name) < 0)
                    panel.hidden = true
                root.quitIfEmpty()
            }
        }

        Text {
            visible: panel.message !== ""
            anchors { fill: parent; margins: 20 }
            text: panel.message
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            color: root.look.text_color
            font.pixelSize: root.look.font_size
        }

        FontMetrics { id: metrics; font.pixelSize: root.look.font_size; font.weight: Font.DemiBold }

        ListView {
            id: list
            anchors { fill: parent; leftMargin: 20; topMargin: 8; bottomMargin: 8 }
            clip: true
            model: panel.rows
            boundsBehavior: Flickable.StopAtBounds
            cacheBuffer: 4000

            // Line up the blurbs, unless a key is unusually long.
            readonly property real keyColumn: {
                const font = metrics.font  // measure again once the bold font is set
                let widest = 0
                for (const row of panel.rows) {
                    const size = metrics.advanceWidth(row.keys)
                    if (size <= root.width * 0.42)
                        widest = Math.max(widest, size)
                }
                return Math.ceil(widest) + 16
            }

            ScrollBar.vertical: Bar { policy: list.contentHeight > list.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }

            delegate: Item {
                id: row
                required property var modelData
                required property int index
                readonly property bool isHeading: modelData.heading !== ""
                readonly property bool isLong: line.width > strip.width

                width: list.width - 20
                height: isHeading ? root.look.font_size * (index ? 2.7 : 2.1)
                                  : root.look.font_size * 1.9 + (isLong ? 10 : 0)

                Text {
                    visible: row.isHeading
                    anchors { left: parent.left; bottom: parent.bottom; bottomMargin: 5 }
                    text: row.modelData.heading
                    textFormat: Text.PlainText
                    color: root.look.text_color
                    opacity: 0.75
                    font.pixelSize: root.look.font_size - 2
                }

                Flickable {
                    id: strip
                    visible: !row.isHeading
                    anchors.fill: parent
                    clip: true
                    interactive: false
                    contentWidth: line.width
                    contentHeight: height
                    ScrollBar.horizontal: Bar { policy: row.isLong ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }

                    Row {
                        id: line
                        height: root.look.font_size * 1.9
                        Text {
                            id: keyText
                            width: Math.max(list.keyColumn, implicitWidth + 16)
                            anchors.verticalCenter: parent.verticalCenter
                            text: row.modelData.keys
                            font.italic: root.look.italic.includes(text)
                            textFormat: Text.PlainText
                            color: root.look.key_color
                            font.pixelSize: root.look.font_size
                            font.weight: Font.DemiBold
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: row.modelData.blurb
                            textFormat: Text.PlainText
                            color: root.look.text_color
                            font.pixelSize: root.look.font_size
                        }
                    }
                }
            }
        }
    }

    component Bar: ScrollBar {
        id: bar
        padding: 2
        minimumSize: 0.1
        contentItem: Rectangle {
            implicitWidth: 6
            implicitHeight: 6
            radius: 3
            color: root.look.text_color
            opacity: bar.pressed ? 0.8 : bar.hovered ? 0.6 : 0.35
        }
    }
}
