// The page's corners on the side of the binding, covered in cloth.
import QtQuick

Item {
    component Corner: Image { source: theme.pieces + "corner-cloth.png" }
    Corner { }
    Corner { anchors.bottom: parent.bottom; mirrorVertically: true }
    Corner { anchors.right: parent.right; mirror: true }
    Corner { anchors.right: parent.right; anchors.bottom: parent.bottom; mirror: true; mirrorVertically: true }
}
