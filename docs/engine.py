import time
from enum import Enum
from collections import deque
import random
import math
import time

class Outcome(Enum):
    NONE = 0
    P1Win = 1
    P2Win = 2
    Draw = 3

class Rules(Enum):
    NONE = 0            # Normal Connect4
    Blindness = 1       # State Uncertainty: Only the players pieces are visible
    Sand = 2            # Transition Uncertainty: Pieces can fall down into adjacent columns
    Simultaneous = 3    # Interaction Uncertainty: Both players move at the same time
    All = 4             # Combined all previous modes

class BoardState:
    def __init__(self, rules=None, seed=None):
        self.rules = list(rules) if rules is not None else []
        self.cols = 7
        self.rows = 6
        self.moves = deque(maxlen=2)
        self.rng = random.Random(seed)

        self.Reset()

    def Reset(self):
        self.board = [[0 for _ in range(self.cols)] for _ in range(self.rows)]
        self.p1Turn = True
        self.gameOver = False
        self.outcome = Outcome.NONE
        self.moves.clear()

    def GetState(self, player=None):
        if any(rule in self.rules for rule in [Rules.Blindness, Rules.All]):
            if player == 1:
                return [[0 if x == 2 else x for x in row] for row in self.board][::-1]
            elif player == 2:
                return [[0 if x == 1 else x for x in row] for row in self.board][::-1]
            else:
                return -1
        else:
            return [row.copy() for row in self.board[::-1]]

    def GetActions(self):
        return [col for col in range(self.cols) if self.board[self.rows - 1][col] == 0]

    def Turn(self, col, col2=None):
        actions = self.GetActions()
        if col not in actions:
            raise ValueError("Invalid action")
        if any(rule in self.rules for rule in [Rules.Simultaneous, Rules.All]):
            if col2 not in actions:
                raise ValueError("Invalid action")
        self.moves.clear()
        if any(rule in self.rules for rule in [Rules.Simultaneous, Rules.All]):
            original_turn = self.p1Turn
            if self.rng.random() < 0.5:
                self.p1Turn = True
                self.Move(col)
                self.p1Turn = False
                self.Move(col2)
            else:
                self.p1Turn = False
                self.Move(col2)
                self.p1Turn = True
                self.Move(col)
            self.p1Turn = original_turn
        else:
            self.Move(col)
        self.CheckBoard()

    def GetDropRow(self, col):
        for row in range(self.rows):
            if self.board[row][col] == 0:
                return row
        return None

    def CheckBoard(self):
        if any(rule in self.rules for rule in [Rules.Blindness, Rules.All]):
            directions = [(0, 1), (1, 1), (1, -1)]
        else:
            directions = [(1, 0), (0, 1), (1, 1), (1, -1)]

        winners = set()
        for row, col in self.moves:
            if self.CountConnected(row, col, directions):
                winners.add(self.board[row][col])
        if len(winners) == 2:
            self.outcome = Outcome.Draw
        elif 1 in winners:
            self.outcome = Outcome.P1Win
        elif 2 in winners:
            self.outcome = Outcome.P2Win
        elif not self.GetActions():
            self.outcome = Outcome.Draw
        self.gameOver = self.outcome != Outcome.NONE

    def CountConnected(self, row, col, directions):
        player = self.board[row][col]
        for dr, dc in directions:
            count = 1
            for sign in (1, -1):
                r = row + dr * sign
                c = col + dc * sign
                while (0 <= r < self.rows and 0 <= c < self.cols and self.board[r][c] == player):
                    count += 1
                    r += dr * sign
                    c += dc * sign
            if count >= 4:
                return True
        return False

    def Print(self):
        for i in range(self.rows - 1, -1, -1):
            print(*self.board[i])

class Connect4(BoardState):
    def CanSlideL(self, row, col):
        return (
            (col > 0)
            and (row is not None and row > 0)
            and ((col - 1) in self.GetActions())
            and (self.board[row - 1][col - 1] == 0)
        )

    def CanSlideR(self, row, col):
        return (
            (col < self.cols - 1)
            and (row is not None and row > 0)
            and ((col + 1) in self.GetActions())
            and (self.board[row - 1][col + 1] == 0)
        )

    def _ResolveSandCol(self, col):
        if not any(rule in self.rules for rule in [Rules.Sand, Rules.All]):
            return col
        curr_col = col
        while curr_col in self.GetActions():
            row = self.GetDropRow(curr_col)
            csl = self.CanSlideL(row, curr_col)
            csr = self.CanSlideR(row, curr_col)
            if not (csl or csr):
                break
            rn = self.rng.random()
            if csl and rn < 0.2:
                curr_col = curr_col - 1
            elif csr and rn > 0.8:
                curr_col = curr_col + 1
            else:
                break
        return curr_col

    def Move(self, col):
        if col in self.GetActions():
            landing_col = self._ResolveSandCol(col)
            row = self.GetDropRow(landing_col)
            if row is not None:
                self.board[row][landing_col] = 1 if self.p1Turn else 2
                self.moves.append((row, landing_col))
        self.p1Turn = not self.p1Turn

# Agent's simulation of Connect4 with limited information and learned transition model
class SimulationState(BoardState):
    def __init__(self, board, rules, p1Turn, rng, transitionModel=None):
        super().__init__(rules)
        self.board = [row.copy() for row in board]
        self.p1Turn = p1Turn
        self.rng = rng
        self.transitionModel = transitionModel
        self.histories = {1: [], 2: []}

    def Move(self, col, landingCol=None):
        if col in self.GetActions():
            if landingCol is not None:
                col = landingCol
            elif any(rule in self.rules for rule in [Rules.Sand, Rules.All]) and self.transitionModel is not None:
                player = 1 if self.p1Turn else 2
                observation = self.histories[player][-1][0][::-1] if self.histories[player] else self.board
                col = self.transitionModel(self.board, col, observation)
            row = self.GetDropRow(col)
            if row is not None:
                self.board[row][col] = 1 if self.p1Turn else 2
                self.moves.append((row, col))
        self.p1Turn = not self.p1Turn

    def Copy(self):
        state = SimulationState(self.board, self.rules, self.p1Turn, self.rng, self.transitionModel)
        state.moves = self.moves.copy()
        state.outcome = self.outcome
        state.gameOver = self.gameOver
        state.histories = {player: history.copy() for player, history in self.histories.items()}
        return state

    def RecordHistory(self, selectedActions):
        for player in (1, 2):
            self.histories[player].append((self.GetState(player), self.GetActions(), selectedActions.get(player), self.outcome))

    def GetActivePlayers(self):
        if any(rule in self.rules for rule in [Rules.Simultaneous, Rules.All]):
            return [1, 2]
        return [1 if self.p1Turn else 2]

    def Turn(self, col, col2=None):
        if any(rule in self.rules for rule in [Rules.Simultaneous, Rules.All]):
            selectedActions = {1: col, 2: col2}
        else:
            player = 1 if self.p1Turn else 2
            selectedActions = {player: col}
        super().Turn(col, col2)
        self.RecordHistory(selectedActions)

class MCTSNode:
    def __init__(self, parent=None, action=None):
        self.parent = parent
        self.action = action
        self.children = {}
        self.visits = 0
        self.totalReward = 0.0

    def UCTScore(self, exploration=math.sqrt(2)):
        if self.visits == 0:
            return float("inf")
        exploitation = self.totalReward / self.visits
        explorationBonus = exploration * math.sqrt(math.log(self.parent.visits) / self.visits)
        return exploitation + explorationBonus

    def GetBestChild(self, rng, exploration=math.sqrt(2)):
        bestScore = max(child.UCTScore(exploration) for child in self.children.values())
        bestChildren = [child for child in self.children.values() if child.UCTScore(exploration) == bestScore]
        return rng.choice(bestChildren)

class MCTSAgent:
    def __init__(self, player, rules=None, seed=None, numParticles=50):
        self.player = player
        self.rules = list(rules) if rules is not None else []
        self.rng = random.Random(seed)
        self.numParticles = numParticles
        self.displacementCounts = {}
        self.contextCounts = {}
        self.Reset()

    def IsBlind(self):
        return any(rule in self.rules for rule in [Rules.Blindness, Rules.All])

    def IsSand(self):
        return any(rule in self.rules for rule in [Rules.Sand, Rules.All])

    def IsSimultaneous(self):
        return any(rule in self.rules for rule in [Rules.Simultaneous, Rules.All])

    def Reset(self):
        self.history = []
        self.state = None
        self.actions = []
        self.outcome = Outcome.NONE
        self.failedStates = set()
        self.futureOwnPieces = []
        empty_board = [[0 for _ in range(7)] for _ in range(6)]
        self.particles = [
            SimulationState(empty_board, self.rules, True, self.rng, self.SampleLandingCol)
            for _ in range(self.numParticles)
        ]
        for p in self.particles:
            p.RecordHistory({})

    def _UpdateParticles(self, action, outcome):
        if len(self.history) <= 1:
            return
        turn = len(self.history) - 1
        obs = self.history[turn]
        surviving = []

        for p in self.particles:
            if p.gameOver:
                if self.IsConsistent(p, obs):
                    surviving.append(p.Copy())
                continue
            for nextState, selectedActions in self.GetPossibleTurns(p, turn, fixedAction=action):
                nextState.CheckBoard()
                if not self.IsConsistent(nextState, obs):
                    continue
                if any(nextState.board[row][col] not in (0, self.player) for row, col in self.futureOwnPieces):
                    continue
                nextState.RecordHistory(selectedActions)
                surviving.append(nextState)
                if len(surviving) >= self.numParticles:
                    break
            if len(surviving) >= self.numParticles:
                break

        # Rejuvenate if particles were lost
        while len(surviving) < self.numParticles:
            if surviving:
                surviving.append(self.rng.choice(surviving).Copy())
            else:
                try:
                    surviving.append(self.SampleHistoryFallback())
                except RuntimeError:
                    board = [row.copy() for row in self.state[::-1]]
                    fallback = SimulationState(board, self.rules, self.player == 1, self.rng, self.SampleLandingCol)
                    fallback.RecordHistory({self.player: action})
                    surviving.append(fallback)

        if getattr(self, "refill", "copy") == "fresh" and outcome == Outcome.NONE:
            board_key = lambda p: tuple(map(tuple, p.board))
            seen = set()
            duplicates = []
            for i, particle in enumerate(surviving):
                key = board_key(particle)
                if key in seen:
                    duplicates.append(i)
                seen.add(key)
            if len(seen) < self.numParticles / 2:
                for _ in range(min(8, len(duplicates))):
                    candidate = SimulationState([[0]*7 for _ in range(6)], self.rules,
                                                True, self.rng, self.SampleLandingCol)
                    candidate.RecordHistory({})
                    for t in range(1, len(self.history)):
                        for child, moves in self.GetPossibleTurns(candidate, t):
                            child.CheckBoard()
                            if self.IsConsistent(child, self.history[t]):
                                child.RecordHistory(moves)
                                candidate = child
                                break
                        else:
                            break
                    else:
                        key = board_key(candidate)
                        if key not in seen:
                            surviving[duplicates.pop()] = candidate
                            seen.add(key)
        self.particles = surviving[:self.numParticles]

    def Observe(self, state, actions, action=None, outcome=Outcome.NONE):
        if self.IsSand() and self.state is not None and action is not None:
            self.LearnTransition(state, action)
        self.state = state
        self.actions = actions
        self.outcome = outcome
        self.history.append((state, actions, action, outcome))
        self.failedStates = set()
        self.futureOwnPieces = [
            (row, col)
            for row, cells in enumerate(self.state[::-1])
            for col, piece in enumerate(cells)
            if piece == self.player
        ]
        if self.IsBlind():
            self._UpdateParticles(action, outcome)

    def GetAction(self, simulations):
        if self.outcome != Outcome.NONE:
            return None
        return self.MCTS(simulations, getattr(self, "exploration", math.sqrt(2)))

    def GetNewPieces(self, oldState, newState, player):
        pieces = []
        for row in range(len(newState)):
            for col in range(len(newState[row])):
                if newState[row][col] == player and oldState[row][col] != player:
                    pieces.append((len(newState) - 1 - row, col))
        return pieces

    def GetContext(self, board, col):
        heights = [0 for _ in range(len(board[0]))]
        for row in range(len(board)):
            for c in range(len(board[row])):
                if board[row][c] != 0:
                    heights[c] = row + 1
        height = heights[col]
        leftLower = col > 0 and heights[col - 1] < height
        rightLower = col < len(heights) - 1 and heights[col + 1] < height
        return (height, leftLower, rightLower)

    def GetInformationSet(self, player, history):
        return (
            player,
            tuple(
                (tuple(tuple(row) for row in board), tuple(actions), action, outcome)
                for board, actions, action, outcome in history
            ),
        )

    def GetPossibleMoves(self, state, actions, action, pieces):
        sand = self.IsSand()
        selectedCols = actions if action is None else [action]
        validCols = state.GetActions()
        moves = []

        for selectedCol in selectedCols:
            if selectedCol not in validCols:
                if pieces is None or pieces == []:
                    moves.append((selectedCol, None))
                continue
            landingCols = validCols if sand else [selectedCol]
            for landingCol in landingCols:
                row = state.GetDropRow(landingCol)
                if row is not None and (pieces is None or (row, landingCol) in pieces):
                    moves.append((selectedCol, landingCol))
        self.rng.shuffle(moves)
        return moves

    def GetPossibleTurns(self, state, turn, fixedAction=None):
        oldBoard, actions, _, _ = self.history[turn - 1]
        newBoard, _, histAction, _ = self.history[turn]
        action = fixedAction if fixedAction is not None else histAction
        blind = self.IsBlind()
        simultaneous = self.IsSimultaneous()
        if simultaneous:
            orders = [(1, 2), (2, 1)]
            self.rng.shuffle(orders)
        else:
            orders = [(1 if state.p1Turn else 2,)]
        pieces = {}
        for player in (1, 2):
            if blind and player != self.player:
                pieces[player] = None
            else:
                pieces[player] = self.GetNewPieces(oldBoard, newBoard, player)
        for order in orders:
            nextState = state.Copy()
            nextState.moves.clear()
            nextState.p1Turn = order[0] == 1
            player = order[0]
            selectedCol = action if player == self.player else None
            moves = self.GetPossibleMoves(nextState, actions, selectedCol, pieces[player])
            for selectedCol, landingCol in moves:
                firstState = nextState.Copy()
                firstState.Move(selectedCol, landingCol)
                if not simultaneous:
                    yield firstState, {player: selectedCol}
                    continue
                player2 = order[1]
                action2 = action if player2 == self.player else None
                moves2 = self.GetPossibleMoves(firstState, actions, action2, pieces[player2])
                for selectedCol2, landingCol2 in moves2:
                    secondState = firstState.Copy()
                    secondState.Move(selectedCol2, landingCol2)
                    secondState.p1Turn = True
                    yield secondState, {player: selectedCol, player2: selectedCol2}

    def IsConsistent(self, state, observation):
        board, actions, action, outcome = observation
        return (
            state.GetState(self.player) == board
            and state.GetActions() == actions
            and state.outcome == outcome
        )

    def LearnTransition(self, state, action):
        pieces = self.GetNewPieces(self.state, state, self.player)
        if not pieces:
            return
        row, landingCol = pieces[0]
        displacement = landingCol - action
        context = self.GetContext(self.state[::-1], action)
        self.displacementCounts[displacement] = self.displacementCounts.get(displacement, 0) + 1
        counts = self.contextCounts.setdefault(context, {})
        counts[displacement] = counts.get(displacement, 0) + 1

    def SampleHistory(self, state, turn):
        if turn == len(self.history):
            return state
        key = (turn, tuple(tuple(row) for row in state.board))
        if key in self.failedStates:
            return None
        for nextState, selectedActions in self.GetPossibleTurns(state, turn):
            nextState.CheckBoard()
            if not self.IsConsistent(nextState, self.history[turn]):
                continue
            if any(nextState.board[row][col] not in (0, self.player) for row, col in self.futureOwnPieces):
                continue
            nextState.RecordHistory(selectedActions)
            result = self.SampleHistory(nextState, turn + 1)
            if result is not None:
                return result
        self.failedStates.add(key)
        return None

    def SampleHistoryFallback(self):
        board = [[0 for _ in range(7)] for _ in range(6)]
        state = SimulationState(board, self.rules, True, self.rng, self.SampleLandingCol)
        state.RecordHistory({})
        result = self.SampleHistory(state, 1)
        if result is None:
            raise RuntimeError("Could not reconstruct game history")
        return result

    def SampleState(self):
        if self.IsBlind():
            return self.rng.choice(self.particles).Copy()
        board = [row.copy() for row in self.state[::-1]]
        p1Turn = (self.player == 1)
        state = SimulationState(board, self.rules, p1Turn, self.rng, self.SampleLandingCol)
        state.RecordHistory({})
        return state

    def SampleLandingCol(self, board, col, observation):
        context = self.GetContext(observation, col)
        counts = self.contextCounts.get(context, {})
        validCols = [c for c in range(len(board[0])) if board[-1][c] == 0]
        if not validCols:
            return col
        globalWeights = []
        for c in validCols:
            d = c - col
            weight = self.displacementCounts.get(d, 0)
            weight += 0.25 ** abs(d)
            globalWeights.append(weight)
        total = sum(globalWeights)
        weights = []
        for c, weight in zip(validCols, globalWeights):
            d = c - col
            weight = counts.get(d, 0) + 5 * weight / total
            weights.append(weight)
        return self.rng.choices(validCols, weights=weights, k=1)[0]

    def rollout_move(self, state, actions):
        policy = getattr(self, "rollout", "random")
        if policy != "random":
            players = [1 if state.p1Turn else 2]
            if policy == "win-block":
                players.append(3 - players[0])
            for player in players:
                wins = []
                for col in actions:
                    row = state.GetDropRow(col)
                    state.board[row][col] = player
                    if state.CountConnected(row, col, [(1,0), (0,1), (1,1), (1,-1)]):
                        wins.append(col)
                    state.board[row][col] = 0
                if wins:
                    return self.rng.choice(wins)
        return self.rng.choice(actions)

    def MCTS(self, simulations, exploration=math.sqrt(2)):
        tree = {}
        rootKey = None
        for iteration in range(simulations):
            if iteration and getattr(self, "deadline", None) and time.perf_counter() >= self.deadline:
                break
            state = self.SampleState()
            if rootKey is None:
                rootKey = self.GetInformationSet(self.player, state.histories[self.player])
            path = []
            # Selection and expansion
            while not state.gameOver:
                selectedActions = {}
                expanded = False
                for player in state.GetActivePlayers():
                    key = self.GetInformationSet(player, state.histories[player])
                    if key not in tree:
                        tree[key] = MCTSNode()
                    node = tree[key]
                    for action in state.GetActions():
                        if action not in node.children:
                            node.children[action] = MCTSNode(parent=node, action=action)
                    child = node.GetBestChild(self.rng, exploration)
                    if child.visits == 0:
                        expanded = True
                    selectedActions[player] = child.action
                    path.append((node, child, player))
                if len(selectedActions) == 2:
                    state.Turn(selectedActions[1], selectedActions[2])
                else:
                    state.Turn(next(iter(selectedActions.values())))
                if expanded:
                    break
            # Simulation
            while not state.gameOver:
                actions = state.GetActions()
                if len(state.GetActivePlayers()) == 2:
                    col = self.rng.choice(actions)
                    col2 = self.rng.choice(actions)
                    state.Turn(col, col2)
                else:
                    state.Turn(self.rollout_move(state, actions))
            winner = state.outcome
            # Backpropagation
            for node, child, player in path:
                if winner == Outcome.Draw:
                    reward = 0.0
                elif ((winner == Outcome.P1Win and player == 1) or (winner == Outcome.P2Win and player == 2)):
                    reward = 1.0
                else:
                    reward = -1.0
                node.visits += 1
                child.visits += 1
                child.totalReward += reward
        root = tree[rootKey]
        best = max(root.children.values(), key=lambda child: child.visits)
        return best.action

class RandomAgent:
    def __init__(self, player, rules=None, seed=None):
        self.player = player
        self.rules = list(rules) if rules is not None else []
        self.rng = random.Random(seed)
        self.Reset()

    def Reset(self):
        self.actions = []

    def Observe(self, state, actions, action=None, outcome=Outcome.NONE):
        self.actions = actions

    def GetAction(self, simulations=None):
        return self.rng.choice(self.actions)

class HeuristicAgent(MCTSAgent):
    def GetAction(self, simulations=10):
        if self.outcome != Outcome.NONE:
            return None
        scores = {action: 0.0 for action in self.actions}
        # Only sample multiple states if state is hidden or transitions are stochastic
        sample_count = simulations if (self.IsBlind() or self.IsSand() or self.IsSimultaneous()) else 1
        for _ in range(sample_count):
            state = self.SampleState()
            simultaneous = len(state.GetActivePlayers()) == 2
            if simultaneous:
                opponentAction = self.rng.choice(self.actions)
            for action in self.actions:
                nextState = state.Copy()
                if simultaneous:
                    if self.player == 1:
                        nextState.Turn(action, opponentAction)
                    else:
                        nextState.Turn(opponentAction, action)
                else:
                    nextState.Turn(action)
                score = self.EvaluateBoard(nextState)
                if not simultaneous and not nextState.gameOver:
                    for response in nextState.GetActions():
                        responseState = nextState.Copy()
                        responseState.Turn(response)
                        if self.EvaluateBoard(responseState) == -10000:
                            score = -10000
                            break
                scores[action] += score
        bestScore = max(scores.values())
        bestActions = [action for action in self.actions if scores[action] == bestScore]
        return self.rng.choice(bestActions)

    def EvaluateBoard(self, state):
        if state.outcome == Outcome.Draw:
            return 0
        if state.outcome != Outcome.NONE:
            if ((state.outcome == Outcome.P1Win and self.player == 1) or (state.outcome == Outcome.P2Win and self.player == 2)):
                return 10000
            return -10000
        directions = [(0, 1), (1, 1), (1, -1)]
        if not self.IsBlind():
            directions.append((1, 0))
        opponent = 3 - self.player
        weights = [0, 1, 4, 16, 64]
        score = 0
        for row in range(state.rows):
            for col in range(state.cols):
                for dr, dc in directions:
                    endRow = row + 3 * dr
                    endCol = col + 3 * dc
                    if not (0 <= endRow < state.rows and 0 <= endCol < state.cols):
                        continue
                    window = [state.board[row + i * dr][col + i * dc] for i in range(4)]
                    own = window.count(self.player)
                    other = window.count(opponent)
                    if other == 0:
                        score += weights[own]
                    elif own == 0:
                        score -= weights[other]
        return score

def PlayGame(rules, agent1, agent2, simulations1=100, simulations2=100, seed=None):
    g = Connect4(rules, seed=seed)
    agents = {1: agent1, 2: agent2}
    simulations = {1: simulations1, 2: simulations2}
    decisionTimes = {1: [], 2: []}
    simultaneous = any(rule in rules for rule in [Rules.Simultaneous, Rules.All])
    for player, agent in agents.items():
        agent.Reset()
        agent.Observe(g.GetState(player), g.GetActions())
    while not g.gameOver:
        if simultaneous:
            players = [1, 2]
        else:
            players = [1 if g.p1Turn else 2]
        selectedActions = {}
        for player in players:
            start = time.perf_counter()
            selectedActions[player] = agents[player].GetAction(simulations[player])
            decisionTimes[player].append(time.perf_counter() - start)
        if simultaneous:
            g.Turn(selectedActions[1], selectedActions[2])
        else:
            g.Turn(selectedActions[players[0]])
        for player, agent in agents.items():
            agent.Observe(g.GetState(player), g.GetActions(), selectedActions.get(player), g.outcome)
    return g.outcome, decisionTimes

if __name__ == "__main__":
    ruleSets = [
        [],
        [Rules.Blindness],
        [Rules.Sand],
        [Rules.Simultaneous],
        [Rules.Blindness, Rules.Sand],
        [Rules.Blindness, Rules.Simultaneous],
        [Rules.Sand, Rules.Simultaneous],
        [Rules.All],
    ]

    for rules in ruleSets:
        rng = random.Random(42)
        agent1 = MCTSAgent(1, rules, seed=rng.randrange(2**32))
        agent2 = HeuristicAgent(2, rules, seed=rng.randrange(2**32))
        outcome, times = PlayGame(rules, agent1, agent2, simulations1=100, simulations2=100, seed=rng.randrange(2**32))

        print("\nRules:", rules)
        print("Outcome:", outcome)
        print("MCTS average time:", sum(times[1]) / len(times[1]))
        print("Heuristic average time:", sum(times[2]) / len(times[2]))