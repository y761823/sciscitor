import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

import "settings"


// The window is a shell: the menu bar, the kit the requests use, and the three
// pages below them. Each page keeps its own state, so switching between them
// loses nothing.
ApplicationWindow {
    id: window
    width: 980
    height: 660
    minimumWidth: 620
    minimumHeight: 440
    visible: true
    title: "Sciscitor"

    // Whatever the last kit operation said stays under the header until the
    // next successful one.
    Connections {
        target: backend

        function onKitChanged() {
            kitNotice.text = ""
        }
    }

    menuBar: MenuBar {
        Menu {
            title: qsTr("Settings")

            MenuItem {
                text: qsTr("Settings\u2026")
                onTriggered: settingsDialog.open()
            }
        }

        // The items are built when the menu opens, so the check mark always
        // matches the kit the next request will use.
        Menu {
            id: kitMenu
            objectName: "kitMenu"
            title: qsTr("Kit")
            onAboutToShow: rebuild()

            function rebuild() {
                let item = kitMenu.takeItem(0)
                while (item) {
                    item.destroy()
                    item = kitMenu.takeItem(0)
                }

                const names = backend.kitNames
                for (let i = 0; i < names.length; ++i) {
                    // Built without a parent: addItem is what places it in the
                    // menu, and a pre-parented item is reported as unplaced.
                    kitMenu.addItem(kitItemComponent.createObject(null, {
                        text: names[i],
                        checked: names[i] === backend.activeKit
                    }))
                }

                kitMenu.addItem(separatorComponent.createObject(null))
                kitMenu.addItem(editComponent.createObject(null))
            }
        }
    }

    Component {
        id: kitItemComponent

        MenuItem {
            checkable: true
            onTriggered: kitNotice.text = backend.selectKit(text)
        }
    }

    Component {
        id: separatorComponent

        MenuSeparator {}
    }

    Component {
        id: editComponent

        MenuItem {
            text: qsTr("Edit kits\u2026")
            onTriggered: settingsDialog.openAt("kits", -1)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                text: qsTr("Kit")
            }

            Label {
                Layout.fillWidth: true
                text: backend.activeKit + "  \u00b7  " + backend.activeModel
                color: palette.mid
                elide: Text.ElideRight
            }

            TabBar {
                id: pages
                objectName: "pages"

                // A tab is as wide as its own label: the styles' own width
                // elides them, and another language's word can be longer than
                // the English one rather than shorter.
                TabButton {
                    text: qsTr("Review")
                }

                TabButton {
                    text: qsTr("Extract")
                }

                TabButton {
                    text: qsTr("Chat")
                }
            }
        }

        Label {
            id: kitNotice
            Layout.fillWidth: true
            visible: text.length > 0
            color: "#b3261e"
            font.pixelSize: 12
            wrapMode: Text.Wrap
            text: ""
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: pages.currentIndex

            ReviewPage {
                objectName: "reviewPage"
                mutedColor: window.palette.mid
            }

            ExtractPage {
                objectName: "extractPage"
                mutedColor: window.palette.mid
                // Editing starts on the prompt the page is extracting with.
                onEditPrompts: settingsDialog.openAt("prompts", backend.activePromptIndex)
            }

            ChatPage {
                objectName: "chatPage"
                mutedColor: window.palette.mid
            }
        }
    }

    SettingsDialog {
        id: settingsDialog
        objectName: "settingsDialog"
    }
}
