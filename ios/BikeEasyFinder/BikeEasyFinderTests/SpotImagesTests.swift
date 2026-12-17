import XCTest
@testable import BikeEasyFinder

final class SpotImagesTests: XCTestCase {
    func testBundledMoodPhotographsDecode() throws {
        let road = try XCTUnwrap(SpotImages.road)
        let coast = try XCTUnwrap(SpotImages.coast)
        XCTAssertGreaterThan(road.size.width, 100)
        XCTAssertGreaterThan(coast.size.width, 100)
    }
}
