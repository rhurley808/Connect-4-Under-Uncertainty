import json
from engine import Connect4, MCTSAgent, Rules

MODES = dict(Regular=[], Blind=[Rules.Blindness], Sand=[Rules.Sand],
             Simultaneous=[Rules.Simultaneous], All=[Rules.All])
LEVELS = dict(Easy=32, Medium=120, Hard=450, Expert=1200)


class Match:
    def __init__(self, mode, level):
        self.mode = mode
        self.budget = LEVELS[level]
        self.game = Connect4(MODES[mode])
        self.ai = MCTSAgent(2, MODES[mode])
        self.observe(None)

    def observe(self, action):
        g = self.game
        self.ai.Observe(g.GetState(2), g.GetActions(), action, g.outcome)

    def play(self, col):
        g = self.game
        if g.gameOver or col not in g.GetActions():
            raise ValueError("Choose an open column.")
        drops = []
        def record(origins):
            heights = [sum(cell != 0 for cell in stack) for stack in zip(*g.board)]
            for _, column in g.moves:
                heights[column] -= 1
            for row, column in g.moves:
                player = g.board[row][column]
                if player == 1 or self.mode not in ("Blind", "All"):
                    origin = origins[player]
                    step = 1 if column >= origin else -1
                    path = [[-1, origin], [5-heights[origin], origin]]
                    for adjacent in range(origin + step, column + step, step):
                        path.extend([[path[-1][0], adjacent], [5-heights[adjacent], adjacent]])
                    drops.append([5-row, column, origin, path])
                heights[column] += 1
        if self.mode in ("Simultaneous", "All"):
            reply = self.ai.GetAction(self.budget)
            g.Turn(col, reply)
            record({1:col, 2:reply})
            self.observe(reply)
            landing = next((c for r,c in g.moves if g.board[r][c]==1), None)
        else:
            g.Turn(col)
            record({1:col})
            landing = g.moves[-1][1]
            self.observe(None)
            if not g.gameOver:
                reply = self.ai.GetAction(self.budget)
                g.Turn(reply)
                record({2:reply})
                self.observe(reply)
        return self.view(col, landing, drops)

    def view(self, col=None, landing=None, drops=()):
        g = self.game
        board = g.board[::-1] if g.gameOver else g.GetState(1)
        winning = set()
        if g.gameOver:
            directions = [(0,1),(1,1),(1,-1)]
            if self.mode not in ("Blind","All"):
                directions.append((1,0))
            for r, row in enumerate(board):
                for c, player in enumerate(row):
                    if player:
                        for dr, dc in directions:
                            cells = [(r+i*dr,c+i*dc) for i in range(4)]
                            if all(0<=y<6 and 0<=x<7 and board[y][x]==player for y,x in cells):
                                winning.update(cells)
        return json.dumps(dict(board=board, winning=sorted(winning), drops=drops, legal=g.GetActions(),
                               outcome=g.outcome.name, chosen=col, landing=landing))
