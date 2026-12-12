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

    // Page the next opening lands on, and the row to select in it. The first
    // page is the plain entry point; a caller that wants another page says so
    // through openAt(), and the jump lasts for that one opening only.
    property string startPage: "common"
    property int startRow: -1

    // The pages, in the order the category list shows them, and the row the
    // window is showing.
    readonly property var pages: ["common", "kits", "prompts"]
    property int page: 0

    // Shrink with the window, so a small window still shows the whole page.
    anchors.centerIn: parent
    width: Math.min(840, parent ? parent.width - 40 : 840)
    height: Math.min(520, parent ? parent.height - 40 : 520)
    modal: true
    title: qsTr("Settings")
    closePolicy: Popup.CloseOnEscape

    onOpened: dialog.load()

    // A jump belongs to the opening that asked for it: the next one starts over
    // on the first page rather than wherever an earlier visit went.
    onClosed: {
        dialog.startPage = dialog.pages[0]
        dialog.startRow = -1
    }

    // Every page fills itself on open, so switching category loses nothing the
    // reader typed before switching. The language is applied last: a page that
    // could not be saved keeps the window open and the language as it was.
    function load() {
        commonPage.load()
        kitPage.load()
        promptPage.load(dialog.startPage === "prompts" ? dialog.startRow : -1)
        dialog.page = Math.max(0, dialog.pages.indexOf(dialog.startPage))
    }

    // OK writes every page; false tells the window to stay open.
    function apply() {
        if (!kitPage.apply())
            return false
        if (!promptPage.apply())
            return false
        return commonPage.apply()
    }

    // Open on one page, at one row of it.
    function openAt(page, row) {
        dialog.startPage = page
        dialog.startRow = row
        dialog.open()
    }

    contentItem: RowLayout {
        spacing: 12

        // The maximum is what holds the column at its width: a nested layout
        // whose children fill its width reports no upper bound, and the row
        // would hand it everything instead of to the pages.
        ColumnLayout {
            Layout.preferredWidth: 140
            Layout.maximumWidth: 140
            Layout.fillHeight: true
            spacing: 2

            Repeater {
                objectName: "categoryList"

                // The names come from qsTr(), so a language change is what
                // re-evaluates this binding; a plain list of strings would
                // keep the language it was built with.
                model: [qsTr("Common"), qsTr("Kits"), qsTr("Prompts")]

                ItemDelegate {
                    required property string modelData
                    // Declaring required properties turns the implicit roles
                    // off, so the row number has to be asked for as well.
                    required property int index

                    Layout.fillWidth: true
                    text: modelData
                    highlighted: dialog.page === index
                    onClicked: dialog.page = index
                }
            }

            Item {
                Layout.fillHeight: true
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
            currentIndex: dialog.page

            CommonSettings {
                id: commonPage
                objectName: "commonSettings"
            }

            KitSettings {
                id: kitPage
                objectName: "kitSettings"
            }

            PromptSettings {
                id: promptPage
                objectName: "promptSettings"
            }
        }
    }

    footer: DialogButtonBox {
        Button {
            text: qsTr("Cancel")
            DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            onClicked: dialog.reject()
        }

        Button {
            text: qsTr("OK")
            highlighted: true
            DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            onClicked: if (dialog.apply()) dialog.accept()
        }
    }
}
