import random
from collections import deque#queue for bfs
import copy
import sys
from pathlib import Path
from time import perf_counter

OUTPUT_TIME = 0.1#leave time to write txt files

#EXPLANATION OF EVOLUTIONARY ALGORITHM

#chromosome: one matrix with 0s for passages and 1s for walls
#initial population: random cells, including border cells, except S and F
#selection: roulette selection and 10% elitism
#crossover: one cut between rows
#mutation: grow a valid copy or use the original random and local edits


class Member:
    def __init__(self,h,w,r_s,c_s,r_f,c_f,r_min,r_max,d_min,d_max):
        self.n = h
        self.m = w
        self.start = (r_s,c_s)
        self.finish = (r_f,c_f)

        self.r_min = r_min
        self.r_max = r_max
        self.d_min = d_min
        self.d_max = d_max

        self.matrix = []
        for i in range(h):
            row = []
            for j in range(w):
                row.append(random.getrandbits(1))
            self.matrix.append(row)

        self.matrix[r_s][c_s] = 0
        self.matrix[r_f][c_f] = 0
        self.score = None
        self.quality = 0

    #usual bfs, distance counts cells including the starting cell
    def bfs(self,start):
        queue = deque([start])
        distances = {start: 1}
        matrix = self.matrix
        directions = [(-1,0),(1,0),(0,1),(0,-1)]

        while queue:
            i,j = queue.popleft()
            distance = distances[(i,j)] + 1
            for di,dj in directions:
                ni = i+di
                nj = j+dj
                if 0 <= ni < self.n and 0 <= nj < self.m:
                    if matrix[ni][nj] == 0 and (ni,nj) not in distances:
                        queue.append((ni,nj))
                        distances[(ni,nj)] = distance
        return distances

    def find_path(self,distances):
        if self.finish in distances:
            return [len(distances),distances[self.finish],1]

        #if F is unreachable, find the nearest reachable cell
        r,c = self.finish
        minimum = self.n+self.m
        for i,j in distances:
            distance = abs(r-i) + abs(c-j)
            if distance < minimum:
                minimum = distance
        return [len(distances),minimum,-1]

    def border_openings(self):
        #S and F are always open
        openings = self.matrix[0].count(0) + self.matrix[-1].count(0)
        for i in range(1,self.n-1):
            if self.matrix[i][0] == 0:
                openings += 1
            if self.matrix[i][-1] == 0:
                openings += 1
        return openings - 2

    #information from full analysis is used to calculate penalties
    def full_analysis(self):
        passable_cells = 0
        edges = 0
        dead_ends = 0
        diagonals = 0
        two_by_two = 0

        matrix = self.matrix
        distances = self.bfs(self.start)
        visited = set(distances)
        components = 1

        for i in range(self.n):
            row = matrix[i]
            for j in range(self.m):
                a = row[j]
                if a == 0:
                    passable_cells += 1

                    #count every edge once, to the right or below
                    if i+1 < self.n and matrix[i+1][j] == 0:
                        edges += 1
                    if j+1 < self.m and row[j+1] == 0:
                        edges += 1

                    #as in the example, S and F are not counted as dead ends
                    if 0 < i < self.n-1 and 0 < j < self.m-1:
                        walls = matrix[i-1][j] + matrix[i+1][j] + row[j-1] + row[j+1]
                        if walls == 3:
                            dead_ends += 1

                    #new connectivity component
                    if (i,j) not in visited:
                        visited.update(self.bfs((i,j)))
                        components += 1

                if i+1 < self.n and j+1 < self.m:
                    #check this 2x2 square
                    #a b
                    #c d
                    b = row[j+1]
                    c = matrix[i+1][j]
                    d = matrix[i+1][j+1]
                    if a == d and b == c:
                        if a != b:
                            diagonals += 1
                        elif a == 0:
                            two_by_two += 1

        path = self.find_path(distances)
        return [passable_cells,edges,components,dead_ends,diagonals,two_by_two,path]

    def calculate_penalties(self):
        information = self.full_analysis()

        passable_cells = information[0]
        edges = information[1]
        components = information[2]
        dead_ends = information[3]
        diagonals = information[4]
        two_by_two = information[5]
        path = information[6]

        #number of independent cycles
        cycles = edges - passable_cells + components

        connectivity_penalty = 1 - path[0]/passable_cells
        component_penalty = components - 1
        border_penalty = self.border_openings()

        d = dead_ends/passable_cells
        dead_ends_penalty = 0
        if self.d_min > d:
            dead_ends_penalty = self.d_min - d
        elif self.d_max < d:
            dead_ends_penalty = d - self.d_max

        path_length_penalty = 0
        if path[2] == 1:
            if self.r_min > path[1]:
                path_length_penalty = self.r_min - path[1]
            elif self.r_max < path[1]:
                path_length_penalty = path[1] - self.r_max
        else:
            #a disconnected maze should still be penalized for a short route
            direct = abs(self.start[0]-self.finish[0]) + abs(self.start[1]-self.finish[1]) + 1
            path_length_penalty = max(0,self.r_min-direct) + path[1] + 2

        penalties = [connectivity_penalty,component_penalty,cycles,
                     diagonals,two_by_two,dead_ends_penalty,path_length_penalty,border_penalty]
        return penalties,passable_cells

    def fitness_function(self):
        if self.score is not None:
            return self.score

        #connectivity_penalty and component_penalty are more important penalties (from my experiments)
        p,passable_cells = self.calculate_penalties()
        main_penalty = (0.9*p[0] + 0.9*p[1]
                        + 0.1*p[2] + 0.55*p[3] + 0.1*p[4]
                        + 0.2*p[5] + 0.3*p[6] + 0.9*p[7])

        #in a perfect maze fitness is one
        self.score = 1/(1+main_penalty)
        self.quality = 0
        if self.score == 1:
            self.quality = passable_cells
        return self.score

    def change_cell(self,i,j):
        if (i,j) == self.start or (i,j) == self.finish:
            return

        self.score = None
        if self.matrix[i][j] == 0:
            self.matrix[i][j] = 1
        else:
            self.matrix[i][j] = 0


def create_population(size,h,w,r_s,c_s,r_f,c_f,r_min,r_max,d_min,d_max):
    population = []
    while len(population) < size:
        member = Member(h,w,r_s,c_s,r_f,c_f,r_min,r_max,d_min,d_max)

        #accept a random maze only if it has at least three structural errors
        border = member.border_openings()
        if border < 3:
            p,_ = member.calculate_penalties()
            if sum(p[1:5]) + border < 3:
                continue
        population.append(member)
    return population


def calculate_fitness_for_population(population,deadline):
    fitnesses = []
    known_scores = {}
    for member in population:
        if perf_counter() >= deadline:
            break
        if member.score is None:

            #bytes give the same dictionary key to copies of one matrix
            key = b"".join(map(bytes,member.matrix))
            if key in known_scores:
                member.score,member.quality = known_scores[key]
            else:
                member.fitness_function()
                known_scores[key] = (member.score,member.quality)
        fitnesses.append(member.score)
    return fitnesses

def crossover(member1,member2):
    child = copy.copy(member1)
    slice_row = random.randint(0,member1.n)
    child.matrix = []
    for i in range(member1.n):
        if i < slice_row:
            child.matrix.append(member1.matrix[i].copy())
        else:
            child.matrix.append(member2.matrix[i].copy())
    child.score = None
    return child


def bend_passage(member,i,j,di,dj):
    #try a short detour at a randomly chosen passage
    n = member.n
    m = member.m
    r1,c1 = i-dj,j+di
    r2,c2 = i+dj,j-di
    depth = random.randint(1,8)
    row = i+di*depth
    col = j+dj*depth

    for r,c in [(r1,c1),(r2,c2),(row,col)]:
        if not (0 < r < n-1 and 0 < c < m-1):
            return False

    matrix = member.matrix
    if matrix[r1][c1] == 1 or matrix[r2][c2] == 1:
        return False
    if matrix[i+di][j+dj] == 0:
        return False

    member.change_cell(i,j)
    for k in range(1,depth+1):
        matrix[r1+k*di][c1+k*dj] = 0
        matrix[r2+k*di][c2+k*dj] = 0
    matrix[row][col] = 0
    return True


def grow_passage(member):
    #try an interior wall with exactly one open neighbor
    matrix = member.matrix
    for attempt in range(24):
        i = random.randint(1,member.n-2)
        j = random.randint(1,member.m-2)
        if matrix[i][j] == 0:
            continue
        walls = matrix[i-1][j] + matrix[i+1][j] + matrix[i][j-1] + matrix[i][j+1]
        #one open neighbor also rules out creating an open 2x2 square
        if walls != 3:
            continue

        #only the four squares around the new passage can change
        blocked_diagonal = False
        for di,dj in [(-1,-1),(-1,1),(1,-1),(1,1)]:
            if matrix[i+di][j+dj] == 0 and matrix[i+di][j] == 1 and matrix[i][j+dj] == 1:
                blocked_diagonal = True
                break
        if not blocked_diagonal:
            member.change_cell(i,j)
            return True
    return False


def mutate(member):
    n = member.n
    m = member.m

    if random.random() < 0.25:
        for i in range(3):
            row = random.randint(0,n-1)
            col = random.randint(0,m-1)
            member.change_cell(row,col)
        return

    #close extra border openings
    matrix = member.matrix
    matrix[0] = [1]*m
    matrix[-1] = [1]*m
    for i in range(1,n-1):
        matrix[i][0] = 1
        matrix[i][-1] = 1
    r_s,c_s = member.start
    r_f,c_f = member.finish
    matrix[r_s][c_s] = 0
    matrix[r_f][c_f] = 0
    member.score = None

    distances = member.bfs(member.start)
    #close passages cut off from S
    for i in range(1,n-1):
        for j in range(1,m-1):
            if matrix[i][j] == 0 and (i,j) not in distances:
                matrix[i][j] = 1

    #choose a random passage and direction
    i,j = random.choice(list(distances))
    di,dj = random.choice([(-1,0),(1,0),(0,1),(0,-1)])
    if 0 < i < n-1 and 0 < j < m-1:
        if random.random() < 0.65 and bend_passage(member,i,j,di,dj):
            return
    #change one passage or open a short strip of walls
    steps = random.randint(1,5)
    for k in range(steps):
        i += di
        j += dj
        if not (0 < i < n-1 and 0 < j < m-1):
            break
        if matrix[i][j] == 0:
            if k == 0:
                member.change_cell(i,j)
            break
        member.change_cell(i,j)


def evolution(population):
    #10% of the population will not change
    n = max(1,len(population)//10)
    ordered = sorted(population,key=lambda member: (member.score,member.quality),reverse=True)
    new_population = ordered[:n]

    #roulette also rewards the fraction of passages in valid mazes
    weights = []
    for member in population:
        density = member.quality/(member.n*member.m)
        weights.append(member.score + 0.2*density)
    parents = random.choices(population,weights=weights,k=2*(len(population)-n))

    for i in range(0,len(parents),2):
        first = parents[i]
        second = parents[i+1]
        child = crossover(first,second)
        if random.random() < 0.3:
            #an unchanged valid parent can gain one passage without changing its S-F path
            valid_copy = (first.score == 1 and child.matrix == first.matrix
                          or second.score == 1 and child.matrix == second.matrix)
            #normal fitness evaluation checks the new dead-end ratio
            if not valid_copy or not grow_passage(child):
                mutate(child)
        new_population.append(child)
    
    return new_population


def find_best_three(best,population):

    #include the previous winners so a good maze cannot be lost
    candidates = sorted(best+population,key=lambda member: (member.score,member.quality),reverse=True)
    best = []
    for member in candidates:
        same_maze = False
        for winner in best:
            if member.matrix == winner.matrix:
                same_maze = True
                break
        if not same_maze:
            best.append(member)
        if len(best) == 3:
            break

    return best


def run(input_data,seed,seconds=175):
    h,w,r_s,c_s,r_f,c_f,r_min,r_max,d_min,d_max = input_data
    random.seed(seed)
    start_time = perf_counter()
    deadline = start_time + seconds - OUTPUT_TIME
    population = create_population(100,h,w,r_s,c_s,r_f,c_f,r_min,r_max,d_min,d_max)

    best = []
    generation = 0
    improve_from = None
    improve_time = 0
    fitnesses = []

    #keep searching briefly after finding three valid mazes
    while True:
        scores = calculate_fitness_for_population(population,deadline)
        best = find_best_three(best,population[:len(scores)])
        if len(scores) == len(population) or not fitnesses:
            fitnesses = scores
        now = perf_counter()
        elapsed = now - start_time

        if now >= deadline:
            break
        if len(best) == 3 and best[2].score == 1:
            if improve_from is None:
                improve_from = generation
                improve_time = elapsed
            if generation-improve_from >= 64 or elapsed-improve_time >= 5:
                break

        population = evolution(population)
        generation += 1

    average = sum(fitnesses)/len(fitnesses) if fitnesses else 0
    return best,generation,elapsed,average


#input has six lines:  width, height, S, F, path range, dead end ratio range
def read_input(filename):
    with open(filename,"r",encoding="utf-8-sig") as f:
        w = int(f.readline())
        h = int(f.readline())

        starting_cell = f.readline().strip()
        r_s,c_s = map(int,starting_cell.strip("()").split(";"))
        finish_cell = f.readline().strip()
        r_f,c_f = map(int,finish_cell.strip("()").split(";"))

        path_range = f.readline().strip()
        r_min,r_max = map(int,path_range.split("-"))
        dead_ratio_range = f.readline().strip()
        d_min,d_max = map(float,dead_ratio_range.split("-"))

    if h < 3 or w < 3 or (r_s,c_s) == (r_f,c_f):
        raise ValueError("Check the maze size and the positions of S and F")
    for i,j in [(r_s,c_s),(r_f,c_f)]:
        top_or_bottom = i in (0,h-1)
        left_or_right = j in (0,w-1)
        if not (0 <= i < h and 0 <= j < w) or top_or_bottom == left_or_right:
            raise ValueError("S and F must be on the border, away from the corners")
        
    return h,w,r_s,c_s,r_f,c_f,r_min,r_max,d_min,d_max

def write_outputs(best,folder,input_id,run_id):

    #write outputs in text files
    for k in range(len(best)):
        member = best[k]
        filename = f"RuslanStetsenkoOutput{input_id}_{run_id}_{k+1}.txt"
        with open(folder/filename,"w",encoding="utf-8",newline="\n") as f:
            for i in range(member.n):
                row = ""
                for j in range(member.m):
                    if (i,j) == member.start:
                        row += "S"
                    elif (i,j) == member.finish:
                        row += "F"
                    elif member.matrix[i][j] == 0:
                        row += "."
                    else:
                        row += "\u25a0"
                f.write(row+"\n")


def main():
    folder = Path(__file__).resolve().parent
    filename = folder/"input1.txt"
    runs = [1,2,3]
    if len(sys.argv) > 1:
        filename = Path(sys.argv[1])
        if not filename.is_file():
            filename = folder/filename
    if len(sys.argv) > 2:
        runs = [int(sys.argv[2])]

    #display command line errors
    if len(sys.argv) > 3:
        raise ValueError("Usage: python RuslanStetsenko.py [inputX.txt] [run number]")
    if not filename.stem.startswith("input") or filename.suffix != ".txt":
        raise ValueError("Expected a file named inputX.txt")
    
    input_id = int(filename.stem[5:])
    if not 1 <= input_id <= 100 or not 1 <= runs[0] <= 100:
        raise ValueError("Input and run numbers must be from 1 to 100")

    input_data = read_input(filename)
    status = 0
    for run_id in runs:
        seed = random.randrange(2**32)
        best,_,_,_ = run(input_data,seed)
        write_outputs(best,folder,input_id,run_id)

        valid = 0
        for member in best:
            if member.score == 1:
                valid += 1
        print(f"Run {run_id}: {valid}/3 valid")
        if valid < 3:
            status = 2
    return status


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError:
        print("Could not read the input or write the output files",file=sys.stderr)
        sys.exit(1)
    except ValueError:
        print("Check the six lines in inputX.txt and the run number",file=sys.stderr)
        sys.exit(1)
