import XCTest

final class DiscoveryFlowTests: XCTestCase {
    @MainActor
    func testSwipeUndoAndSavedDetail() throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-hasCompletedOnboarding", "NO", "-AppleLanguages", "(ja)"]
        app.launch()
        XCTAssertTrue(app.buttons["はじめる"].waitForExistence(timeout: 10))
        app.buttons["はじめる"].tap()
        XCTAssertTrue(app.buttons["3時間"].waitForExistence(timeout: 5))
        app.buttons["3時間"].tap()
        attachScreenshot("conditions", app: app)
        app.buttons["この条件で見つける"].tap()
        XCTAssertTrue(app.buttons["詳細"].waitForExistence(timeout: 20))
        attachScreenshot("discovery", app: app)
        // Horizontal gesture records a reaction; undo must bring back the same candidate.
        let start = app.coordinate(withNormalizedOffset: CGVector(dx: 0.3, dy: 0.4))
        let end = app.coordinate(withNormalizedOffset: CGVector(dx: 0.85, dy: 0.4))
        start.press(forDuration: 0.1, thenDragTo: end)
        XCTAssertTrue(app.buttons["取り消す"].waitForExistence(timeout: 3))
        app.buttons["取り消す"].tap()
        XCTAssertTrue(app.staticTexts["3件中1件目"].waitForExistence(timeout: 3))
        end.press(forDuration: 0.1, thenDragTo: start)
        XCTAssertTrue(app.buttons["取り消す"].waitForExistence(timeout: 3))
        app.buttons["取り消す"].tap()
        XCTAssertTrue(app.staticTexts["3件中1件目"].waitForExistence(timeout: 3))
        app.buttons["訪問済み"].tap()
        XCTAssertTrue(app.buttons["取り消す"].waitForExistence(timeout: 3))
        app.buttons["取り消す"].tap()
        XCTAssertTrue(app.staticTexts["3件中1件目"].waitForExistence(timeout: 3))
        app.buttons["興味あり"].tap()
        XCTAssertTrue(app.staticTexts["3件中2件目"].waitForExistence(timeout: 3))
        let saved = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "興味あり ")).firstMatch
        saved.tap()
        XCTAssertTrue(app.buttons["油山展望台周辺の保存を管理"].waitForExistence(timeout: 5))
        attachScreenshot("saved", app: app)
        app.buttons.containing(.staticText, identifier: "油山展望台周辺").firstMatch.tap()
        XCTAssertTrue(app.buttons["ここに行く"].waitForExistence(timeout: 5))
        attachScreenshot("detail", app: app)
    }

    @MainActor
    private func attachScreenshot(_ name: String, app: XCUIApplication) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
