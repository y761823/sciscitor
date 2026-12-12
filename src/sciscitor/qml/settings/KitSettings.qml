import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


// The Kits page of the settings window: every kit in the list on the left,
// the fields of the selected one on the right. The draft lives here, so
// nothing reaches the backend until the window calls apply() from its OK.
Item {
    id: page

    // Row of the list the form is editing.
    property int selected: 0

    // What the backend answered when the last save was tried.
    property string error: ""

    // Fill the draft from the backend; the window calls this on open.
    function load() {
        draft.clear()
        const kits = backend.kits
        for (let i = 0; i < kits.length; ++i)
            draft.append(copyOf(kits[i]))
        page.error = ""
        page.selected = backend.activeKitIndex
        page.showKit(page.selected)
    }

    // Write the draft back; false tells the window to stay open.
    function apply() {
        const kits = []
        for (let i = 0; i < draft.count; ++i)
            kits.push(copyOf(draft.get(i)))
        // The selected row is the kit the window should use afterwards.
        page.error = backend.saveKits(kits, draft.get(page.selected).name)
        return page.error === ""
    }

    function copyOf(kit) {
        return {
            name: kit.name,
            baseUrl: kit.baseUrl,
            apiKey: kit.apiKey,
            model: kit.model,
            contextWindow: kit.contextWindow
        }
    }

    function showKit(index) {
        if (index < 0 || index >= draft.count)
            return
        // The list highlights the row the form is editing, even after a
        // removal moved the remaining rows up.
        kitList.currentIndex = index
        const kit = draft.get(index)
        nameField.text = kit.name
        urlField.text = kit.baseUrl
        keyField.text = kit.apiKey
        modelField.text = kit.model
        windowField.text = kit.contextWindow
    }

    function taken(name) {
        for (let i = 0; i < draft.count; ++i) {
            if (draft.get(i).name === name)
                return true
        }
        return false
    }

    function uniqueName(base) {
        let name = base
        let number = 2
        while (taken(name))
            name = base + " " + number++
        return name
    }

    function add(fields) {
        const kit = copyOf(fields)
        kit.name = uniqueName(kit.name)
        draft.append(kit)
        page.selected = draft.count - 1
        page.showKit(page.selected)
        page.error = ""
    }

    ListModel {
        id: draft
    }

    onSelectedChanged: page.showKit(page.selected)

    RowLayout {
        anchors.fill: parent
        spacing: 16

        // Capped as well as preferred: the list inside fills its width, which
        // otherwise leaves this column without an upper bound beside the form.
        ColumnLayout {
            Layout.preferredWidth: 180
            Layout.maximumWidth: 180
            Layout.fillHeight: true
            spacing: 8

            ListView {
                id: kitList
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: draft
                currentIndex: page.selected
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}

                delegate: ItemDelegate {
                    width: ListView.view.width
                    text: name
                    highlighted: ListView.isCurrentItem
                    onClicked: {
                        page.selected = index
                        page.error = ""
                    }
                }
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Add")
                onClicked: page.add(backend.kitTemplate)
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Duplicate")
                enabled: draft.count > 0
                onClicked: page.add(draft.get(page.selected))
            }

            Button {
                Layout.fillWidth: true
                text: qsTr("Remove")
                // One kit always has to remain, since it is what requests use.
                enabled: draft.count > 1
                onClicked: {
                    draft.remove(page.selected)
                    page.selected = Math.min(page.selected, draft.count - 1)
                    page.showKit(page.selected)
                    page.error = ""
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8

            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 12
                rowSpacing: 8

                Label {
                    text: qsTr("Name")
                }

                TextField {
                    id: nameField
                    Layout.fillWidth: true
                    placeholderText: qsTr("Name of this kit")
                    onTextEdited: draft.setProperty(page.selected, "name", text)
                }

                Label {
                    text: qsTr("Base URL")
                }

                TextField {
                    id: urlField
                    Layout.fillWidth: true
                    placeholderText: "http://127.0.0.1:11434/v1"
                    selectByMouse: true
                    onTextEdited: draft.setProperty(page.selected, "baseUrl", text)
                }

                Label {
                    text: qsTr("API key")
                }

                TextField {
                    id: keyField
                    Layout.fillWidth: true
                    placeholderText: qsTr("Any value works for local servers")
                    selectByMouse: true
                    onTextEdited: draft.setProperty(page.selected, "apiKey", text)
                }

                Label {
                    text: qsTr("Model")
                }

                TextField {
                    id: modelField
                    Layout.fillWidth: true
                    placeholderText: "qwen3:14b"
                    onTextEdited: draft.setProperty(page.selected, "model", text)
                }

                Label {
                    text: qsTr("Context window")
                }

                TextField {
                    id: windowField
                    Layout.fillWidth: true
                    placeholderText: qsTr("0 hides the percentage")
                    validator: IntValidator {
                        bottom: 0
                    }
                    inputMethodHints: Qt.ImhDigitsOnly
                    onTextEdited: draft.setProperty(page.selected, "contextWindow", text)
                }
            }

            Label {
                Layout.fillWidth: true
                visible: page.error.length > 0
                text: page.error
                color: "#b3261e"
                wrapMode: Text.Wrap
            }

            Item {
                Layout.fillHeight: true
            }
        }
    }
}
