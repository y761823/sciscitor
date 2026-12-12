import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


// Configuration window of the application: a category list on the left and
// one page per category beside it. A page is a plain item exposing load() to
// fill itself and apply() to write itself back; adding a category means one
// more entry in the list and one more item in the stack. Nothing reaches the
// backend until OK, so Cancel really is a cancel.
Dialog {
    id: dialog

    // Shrink with the window, so a small window still shows the whole page.
    anchors.centerIn: parent
    width: Math.min(840, parent ? parent.width - 40 : 840)
    height: Math.min(520, parent ? parent.height - 40 : 520)
    modal: true
    title: "Settings"
    closePolicy: Popup.CloseOnEscape

    onOpened: dialog.load()

    function load() {
        kitPage.load()
    }

    function apply() {
        return kitPage.apply()
    }

    contentItem: RowLayout {
        spacing: 12

        ListView {
            id: categories
            Layout.preferredWidth: 140
            Layout.fillHeight: true
            clip: true
            model: ["Kits"]
            currentIndex: 0

            delegate: ItemDelegate {
                width: ListView.view.width
                text: modelData
                highlighted: ListView.isCurrentItem
            }
        }

        Rectangle {
            Layout.fillHeight: true
            width: 1
            color: palette.mid
            opacity: 0.4
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: categories.currentIndex

            KitSettings {
                id: kitPage
                objectName: "kitSettings"
            }
        }
    }

    footer: DialogButtonBox {
        Button {
            text: "Cancel"
            DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            onClicked: dialog.reject()
        }

        Button {
            text: "OK"
            highlighted: true
            DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            onClicked: if (dialog.apply()) dialog.accept()
        }
    }
}
