import SwiftUI

struct RecommendationCardView: View {
    private struct LastAction {
        let spot: TouringSpot
        let previous: SpotReaction?
        let index: Int
        let reaction: SpotReaction
    }

    @ObservedObject var viewModel: SearchViewModel
    @ObservedObject var appState: AppState
    let onShowDetail: (TouringSpot) -> Void
    let onShowInterested: () -> Void
    let onChangeConditions: () -> Void
    let onTryAgain: () -> Void

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @State private var dragOffset: CGFloat = 0
    @State private var currentIndex = 0
    @State private var lastAction: LastAction?
    @State private var undoTask: Task<Void, Never>?

    private var currentSpot: TouringSpot? {
        guard viewModel.spots.indices.contains(currentIndex) else { return nil }
        return viewModel.spots[currentIndex]
    }

    var body: some View {
        Group {
            if let spot = currentSpot {
                GeometryReader { geometry in
                    ScrollView {
                        VStack(alignment: .leading, spacing: 16) {
                            HStack {
                                VStack(alignment: .leading, spacing: 3) {
                                    Text("次の、好きな景色へ。")
                                        .font(AppTypography.font(.title2, weight: .bold))
                                    Text("\(viewModel.criteria.durationLabel) ・ \(viewModel.criteria.highwayLabel == "使わない" ? "下道でゆっくり" : "高速道路もOK")")
                                        .font(AppTypography.font(.caption))
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                Text("\(currentIndex + 1) / \(viewModel.spots.count)")
                                    .font(AppTypography.font(.subheadline, weight: .semibold))
                                    .foregroundStyle(AppTheme.brand)
                                    .padding(10)
                                    .background(AppTheme.brandSoft, in: Capsule())
                                    .accessibilityLabel("\(viewModel.spots.count)件中\(currentIndex + 1)件目")
                            }

                            SpotHero(spot: spot, height: max(340, min(500, geometry.size.height - 100)))
                                .overlay(alignment: dragOffset > 0 ? .topLeading : .topTrailing) {
                                    if abs(dragOffset) > 20 {
                                        Text(dragOffset > 0 ? "LIKE" : "PASS")
                                            .font(AppTypography.font(.largeTitle, weight: .bold))
                                            .padding(10)
                                            .foregroundStyle(dragOffset > 0 ? Color.green : AppTheme.brand)
                                            .background(.black.opacity(0.65), in: RoundedRectangle(cornerRadius: 8))
                                            .rotationEffect(.degrees(dragOffset > 0 ? -12 : 12))
                                            .padding(24)
                                            .accessibilityHidden(true)
                                    }
                                }
                                .offset(x: reduceMotion ? 0 : dragOffset)
                                .rotationEffect(.degrees(reduceMotion ? 0 : Double(dragOffset / 30)))
                                .simultaneousGesture(
                                    DragGesture(minimumDistance: 25)
                                        .onChanged { value in
                                            guard abs(value.translation.width) > abs(value.translation.height) * 1.5 else { return }
                                            dragOffset = value.translation.width
                                        }
                                        .onEnded { value in
                                            if abs(value.translation.width) > 100 && abs(value.translation.width) > abs(value.translation.height) * 1.5 {
                                                select(value.translation.width > 0 ? .interested : .notInterested, for: spot)
                                            }
                                            withAnimation(reduceMotion ? nil : .spring(response: 0.3)) { dragOffset = 0 }
                                        }
                                )
                                .accessibilityAction(named: "興味あり") { select(.interested, for: spot) }
                                .accessibilityAction(named: "今回は違う") { select(.notInterested, for: spot) }
                                .accessibilityAction(named: "詳しく見る") { onShowDetail(spot) }

                            Text("左でパス · 右で興味あり")
                                .font(AppTypography.font(.caption))
                                .foregroundStyle(.secondary)
                                .frame(maxWidth: .infinity)
                            TimeSummary(spot: spot)
                            SpotMapView(spot: spot)
                                .frame(height: 180)
                                .clipShape(RoundedRectangle(cornerRadius: 14))
                            ReasonBlock(reason: spot.recommendationReason)

                            ForEach(viewModel.recommendationWarnings, id: \.self) { warning in
                                StatusNotice(
                                    kind: .info,
                                    title: "検索範囲を広げました",
                                    message: warning
                                )
                            }

                            Text("最終確認 \(spot.verifiedAt.formatted(date: .abbreviated, time: .omitted)) · 出発前に営業・道路状況を確認してください。")
                                .font(AppTypography.font(.caption))
                                .foregroundStyle(.secondary)
                        }
                        .padding(.horizontal, 16)
                        .padding(.vertical, 12)
                    }
                    .safeAreaInset(edge: .bottom) {
                        reactionArea(for: spot)
                    }
                }
            } else {
                completionView
            }
        }
        .navigationTitle("見つける")
        .toolbar {
            ToolbarItem(placement: .principal) { BrandHeading() }
            ToolbarItem(placement: .topBarTrailing) {
                Button("条件を変更", systemImage: "slider.horizontal.3", action: onChangeConditions)
                    .frame(minWidth: 44, minHeight: 44)
            }
        }
        .navigationBarTitleDisplayMode(.inline)
        .overlay(alignment: .bottom) {
            if let lastAction {
                UndoBanner(message: "「\(lastAction.reaction.label)」を記録しました") {
                    undo()
                }
                .padding(.bottom, dynamicTypeSize.isAccessibilitySize ? 300 : 156)
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        .onDisappear { undoTask?.cancel() }
    }

    private func reactionArea(for spot: TouringSpot) -> some View {
        VStack(spacing: 12) {
            Group {
                if dynamicTypeSize.isAccessibilitySize {
                    VStack(spacing: 8) { reactionButtons(for: spot) }
                } else {
                    HStack(alignment: .center, spacing: 12) { reactionButtons(for: spot) }
                }
            }
            HStack {
                Label("見つける", systemImage: "safari.fill")
                    .foregroundStyle(AppTheme.brand)
                Spacer()
                Button(action: onShowInterested) {
                    Label("興味あり \(appState.savedSpots.count)", systemImage: "heart")
                }
                .foregroundStyle(.secondary)
                .frame(minHeight: 44)
            }
            .font(AppTypography.font(.caption, weight: .semibold))
            .padding(.horizontal, 12)
        }
        .padding(.horizontal, 20)
        .padding(.top, 12)
        .background(.bar)
    }

    @ViewBuilder
    private func reactionButtons(for spot: TouringSpot) -> some View {
        roundAction("今回は違う", icon: "xmark", color: AppTheme.brand) { select(.notInterested, for: spot) }
        roundAction("訪問済み", icon: "mappin.and.ellipse", color: .orange, small: true) { select(.visited, for: spot) }
        roundAction("詳細", icon: "info", color: .blue, small: true, advances: false) { onShowDetail(spot) }
        roundAction("興味あり", icon: "heart.fill", color: Color(red: 0.03, green: 0.65, blue: 0.47)) { select(.interested, for: spot) }
    }

    private func roundAction(_ title: String, icon: String, color: Color, small: Bool = false,
                             advances: Bool = true, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Group {
                if dynamicTypeSize.isAccessibilitySize {
                    Label(title, systemImage: icon)
                        .font(AppTypography.font(.body, weight: .semibold))
                        .frame(maxWidth: .infinity, minHeight: 48)
                } else {
                    VStack(spacing: 6) {
                        Image(systemName: icon)
                            .font(.system(size: small ? 23 : 30, weight: .bold))
                            .frame(width: small ? 52 : 64, height: small ? 52 : 64)
                            .background(Color(uiColor: .systemBackground), in: Circle())
                            .overlay(Circle().stroke(color.opacity(0.25), lineWidth: 1))
                            .shadow(color: color.opacity(0.12), radius: 8, y: 3)
                        Text(title).font(AppTypography.font(.caption2, weight: .semibold))
                    }
                    .frame(maxWidth: .infinity)
                }
            }
            .foregroundStyle(color)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(title)
        .accessibilityHint(advances ? "記録して次の候補へ進みます" : "場所と所要時間の詳細を表示します")
    }

    private var completionView: some View {
        ContentUnavailableView {
            Label("候補をすべて確認しました", systemImage: "checkmark.circle")
        } description: {
            Text("保存した場所を見直すか、条件を変えてもう一度提案を受けられます。")
        } actions: {
            Button("興味ありを見る", action: onShowInterested)
                .buttonStyle(.borderedProminent)
                .tint(AppTheme.brand)
            Button("条件を変更", action: onChangeConditions)
            Button("同じ条件で再提案", action: onTryAgain)
        }
    }

    private func select(_ reaction: SpotReaction, for spot: TouringSpot) {
        undoTask?.cancel()
        let action = LastAction(
            spot: spot,
            previous: appState.react(to: spot, as: reaction),
            index: currentIndex,
            reaction: reaction
        )
        withAnimation(reduceMotion ? nil : .easeInOut(duration: 0.25)) {
            currentIndex += 1
            lastAction = action
        }
        undoTask = Task {
            try? await Task.sleep(for: .seconds(5))
            guard !Task.isCancelled else { return }
            await MainActor.run {
                withAnimation(reduceMotion ? nil : .default) { lastAction = nil }
            }
        }
    }

    private func undo() {
        guard let action = lastAction else { return }
        undoTask?.cancel()
        appState.restoreReaction(for: action.spot, to: action.previous)
        withAnimation(reduceMotion ? nil : .easeInOut(duration: 0.25)) {
            currentIndex = action.index
            lastAction = nil
        }
    }
}
