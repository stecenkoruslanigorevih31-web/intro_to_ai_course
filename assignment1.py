import heapq

INFINITY = 100000000


class BoardElement:

    def __init__(self,x,y):
        self.x = x
        self.y = y

class Enemy(BoardElement):
    pass


class Demogorgon(Enemy):
    def __init__(self,x,y):
        self.moore_neighborhood = True
        self.radius_of_attack = 1
        self.radius_of_attack_blindfold = 0
        self.type = 'D'
        super().__init__(x,y)

class USarmy(Enemy):
    def __init__(self,x,y):
        self.moore_neighborhood = False
        self.radius_of_attack = 1
        self.radius_of_attack_blindfold = 1
        self.type = 'A'
        super().__init__(x,y)

class Vecna(Enemy):
    def __init__(self,x,y):
        self.moore_neighborhood = True
        self.radius_of_attack = 2
        self.radius_of_attack_blindfold = 1
        self.type = 'V'
        super().__init__(x,y)

class Mike(BoardElement):
    def __init__(self, mode):
        self.x = 0
        self.y = 0
        self.type = 'M'

        self.has_blindfold = False
        self.has_eleven = False

        #mode = 1 - without walkie-talkie (perception region radius = 1)
        #mode = 2 - with walkie-talkie (perception radius = 2)
        self.mode = mode

class Eleven(BoardElement):
    def __init__(self,x,y):
        self.x = x
        self.y = y
        self.type = 'E'

class Blindfold(BoardElement):
    def __init__(self,x,y):
        self.x = x
        self.y = y
        self.type = 'B'

class Gate(BoardElement):
    def __init__(self,x,y):
        self.x = x
        self.y = y
        self.type = 'G'

#? - mike do not see this cell
#P - enemy attack region
#O - open cell

class Board:
    def __init__(self):
        
        self.elements = [['?' for i in range(11)] for j in range(11)]
        self.elements[0][0] = 'O'

        self.enemies = []
        self.eleven = None
        self.blindfold = None
        self.gate = None
        self.base_elements = None
        self.protected = False

    #coordinates and type(some char) of item
    def add(self, x, y, type):
        self.elements[y][x] = type
        if type == 'E' and self.eleven is None:
            self.eleven = (x,y)
        elif type == 'B':
            self.blindfold = (x,y)
        elif type == 'G':
            self.gate = (x,y)

    #add element using class BoardElement
    def addE(self, boardElement):
        self.add(boardElement.x, boardElement.y, boardElement.type)
        if isinstance(boardElement, Enemy):
            self.enemies.append(boardElement)

    def getNeighbors(self, x, y):
        #get neighbors of cell if their position is legal

        neighbors = []
        for i,j in [(1,0), (0,1), (-1,0), (0,-1)]:
            if (x+i)>10 or (x+i)<0 or (y+j)>10 or (y+j)<0:
                continue
            else:
                neighbors.append((x+i,y+j))
        return neighbors

    def checkSafety(self, x, y, base=False):
        elements = self.elements
        if base and self.base_elements is not None:
            elements = self.base_elements

        return elements[y][x] not in ['?', 'D', 'V', 'A', 'P']
    
    def activateBlindfold(self):
        #keep the old map for routes before meeting eleven and finding blindfold
        self.base_elements = [r[:] for r in self.elements]
        self.protected = True

        #make dangerous cells unkknown(some of them may be safe now)
        for y in range(11):
            for x in range(11):
                if self.elements[y][x] == 'P':
                    self.elements[y][x] = '?'

    def printBoard(self):
        for r in self.elements:
            print(' '.join(r))

#a* search
class Search:
    def __init__(self, board):
        self.board = board

    def heuristic(self, start, finish):
        return abs(start[0] - finish[0]) + abs(start[1] - finish[1])
    
    #this function calculates the shortest path
    #forbidden is the cell containing blindfold or eleven if we want to avoid it
    #base= True uses the map saved before protection was activated
    def find_path(self, start, finish, forbidden=None, base=False):
        #queue contains estimated total cost, actual steps, and position
        #in the beginning there is just starting cell

        open_cells = [(self.heuristic(start,finish), 0, start)]

        #for each cell there is the best score
        best_score = {start: 0}

        #history of moves
        history = {}

        while open_cells:
            #v,z,current - total estimated cost, actual cost, position
            #get the cell with lowest cost from the queue
            v, z, current = heapq.heappop(open_cells)
            
            if z != best_score[current]:
                continue

            #return path if current is finish
            if current == finish:
                return self.reconstruct_path(history, current)

            #check all neighbors of current cell
            for n in self.board.getNeighbors(current[0], current[1]):
                if n == forbidden:
                    continue
                    
                #cannot walk in dangereous cell
                if not self.board.checkSafety(n[0],n[1],base):
                    continue
                new_z = z+1


                if new_z < best_score.get(n, INFINITY):
                    best_score[n] = new_z
                    history[n] = current

                    new_v = new_z + self.heuristic(n,finish)

                    heapq.heappush(open_cells, (new_v, new_z, n))
        return None

    def reconstruct_path(self,history, current):
        path = [current]

        while current in history:
            current = history[current]
            path.append(current)

        #reverse the path to get it from start to finish
        path.reverse()
        return path

    def path_length(self, start, finish, base=False):
        path = self.find_path(start,finish,base=base)
        if path is None:
            return INFINITY
        return len(path)-1

    def shortest_solution(self):
        start = (0,0)
        eleven = self.board.eleven
        blindfold = self.board.blindfold
        gate = self.board.gate

        start_to_eleven = self.path_length(start,eleven,base=True)
        eleven_to_gate = self.path_length(eleven,gate,base=True)

        #walk through eleven using only cells safe without protection
        answer = start_to_eleven + eleven_to_gate

        if self.board.protected:
            start_to_blindfold = self.path_length(start,blindfold,base=True)
            eleven_to_blindfold = self.path_length(eleven,blindfold,base=True)
            protected_eleven_to_gate = self.path_length(eleven,gate)
            protected_blindfold_to_gate = self.path_length(blindfold,gate)

            #collect blindfold before Eleven
            blindfold_first = (start_to_blindfold + eleven_to_blindfold
                               + protected_eleven_to_gate)

            #find Eleven before blindfold
            eleven_first = (start_to_eleven + eleven_to_blindfold
                            + protected_blindfold_to_gate)
            answer = min(answer,blindfold_first,eleven_first)

        if answer >= INFINITY:
            return -1
        return answer


class Interactor:
    def __init__(self, game):
        self.game = game

    def read(self):
        board = self.game.board
        mike = self.game.mike

        #unlisted cells in mike perception region are safe
        for y in range(max(0,mike.y-mike.mode), min(10,mike.y+mike.mode)+1):
            for x in range(max(0,mike.x-mike.mode), min(10,mike.x+mike.mode)+1):
                board.add(x,y,'O')

        n = int(input())
        enemies = {'D': Demogorgon, 'A': USarmy, 'V': Vecna}
        for i in range(n):
            x, y, type = input().split()
            x, y = int(x), int(y)
            if type in enemies:
                board.addE(enemies[type](x,y))
            else:
                board.add(x,y,type)

    def move(self, x, y):
        board = self.game.board
        mike = self.game.mike
        print('m', x, y, flush=True)
        mike.x, mike.y = x, y

        found_eleven = not mike.has_eleven and (x,y) == board.eleven
        if found_eleven:
            mike.has_eleven = True

        if (x,y) == board.blindfold:
            mike.has_blindfold = True

        if mike.has_blindfold and mike.has_eleven and not board.protected:
            board.activateBlindfold()

            #cells must be explored again because dangerous zones changed
            self.game.visited = set()

        self.read()
        if found_eleven:
            words = input().split()
            gate = Gate(int(words[-2]), int(words[-1]))
            board.addE(gate)
        self.game.visited.add((x,y))

    def end(self, answer):
        print('e', answer, flush=True)

class Game:
    def __init__(self, board):
        self.board = board
        self.interactor = Interactor(self)
        self.search = Search(board)
        self.visited = set()

    def move_to(self, finish, forbidden=None):
        if finish is None:
            return False
        
        start = (self.mike.x,self.mike.y)
        path = self.search.find_path(start,finish,forbidden)
        if path is None:
            return False
        for x,y in path[1:]:
            self.interactor.move(x,y)
        return True

    def explore(self, forbidden_type=None):
        while True:
            forbidden = None
            if forbidden_type == 'B':
                forbidden = self.board.blindfold
            elif forbidden_type == 'E':
                forbidden = self.board.eleven

            start = (self.mike.x,self.mike.y)

            #find all possible targets
            targets = []
            for y in range(11):
                for x in range(11):
                    if (x,y) in self.visited or (x,y) == forbidden:
                        continue
                    if self.board.checkSafety(x,y):
                        targets.append((x,y))
            
            #try targets with the smallest distance first
            targets.sort(key=lambda cell: self.search.heuristic(start,cell))
            moved = False
            for target in targets:
                if self.move_to(target,forbidden):
                    moved = True
                    break
                    
            if not moved:
                return

    def run(self):
        mode = int(input())
        mike = Mike(mode)
        self.mike = mike
        self.board.addE(mike)

        #add Eleven 
        eleven_x, eleven_y = map(int, input().split())
        eleven = Eleven(eleven_x, eleven_y)
        self.board.addE(eleven)


        self.interactor.read()
        self.visited.add((0,0))

        #first explore without collecting blindfold
        self.explore('B')
        if not mike.has_eleven:
            #blindfold may be on the only way to eleven
            if not self.move_to(self.board.blindfold):
                self.interactor.end(-1)
                return

            #explore with collecting blindfold
            self.explore('E')
            if not self.move_to(self.board.eleven):
                self.interactor.end(-1)
                return
        else:
            #if eleven was found before blindfold, go to blindfold
            self.move_to(self.board.blindfold)

        #before activation all reachable cells except the second item were explored
        #any route to an unseen part already passes that item and activates blindfold
        if self.board.protected:
            self.explore()

        #find the shortest solution, using the information after exploring
        answer = self.search.shortest_solution()
        if answer != -1:
            self.move_to(self.board.gate)
        self.interactor.end(answer)



board = Board()
game = Game(board)
game.run()
