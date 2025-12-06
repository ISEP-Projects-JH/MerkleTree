from typing import Optional, List

from dataclasses import dataclass

@dataclass
class PerfectTreeNode:
    size: int
    val: object


class PerfectTree:
    def __init__(self, update_root):
        self.root: object = None                               # object
        self.left_sub: List[PerfectTreeNode] = []              # list
        self.right_sub: Optional["PerfectTree"] = None         # PerfectTree or None
        self.update_root = update_root
        self.inner_size = 0

    @property
    def right_size(self):
        if self.right_sub is None:
            return 0
        return self.right_sub.size

    @property
    def left_size(self):
        return self.inner_size - self.right_size

    @property
    def size(self):
        return self.inner_size

    def is_full(self):
        return self.left_size == self.right_size

    def to_list(self) -> List[PerfectTreeNode]:
        if self.size == 2:
            return self.left_sub
        new_root = PerfectTreeNode(size=len(self.left_sub), val=self.root)
        result: List[PerfectTreeNode] = [new_root] + self.left_sub
        if self.right_sub is not None:
            result.extend(self.right_sub.to_list())
        return result

    def add(self, new_val):

        if self.size == 0:
            self.inner_size += 1
            node = PerfectTreeNode(size=0, val=new_val)
            self.left_sub = [node]
            self.root = self.update_root(self.left_sub[0].val, None)
            return
        if self.size == 1:
            self.inner_size += 1
            node = PerfectTreeNode(size=0, val=new_val)
            self.left_sub.append(node)
            self.right_sub = PerfectTree(self.update_root)
            self.root = self.update_root(self.left_sub[0].val, new_val)
            self.left_sub = [PerfectTreeNode(size=1, val=self.root)] + self.left_sub
            return

        if self.is_full():
            new_left = self.to_list()
            new_right = PerfectTree(self.update_root)

            new_root = self.update_root(self.left_sub[0].val, self.right_sub.root)

            self.root = new_root
            self.left_sub = new_left
            self.right_sub = new_right
        self.inner_size += 1
        self.right_sub.add(new_val)
        self.root = self.update_root(self.left_sub[0].val, self.right_sub.root)

    def get(self, index: int):
        if index >= self.size:
            return None
        if index < self.left_size:
            begin = self.left_size >> 1
            trav = 0
            node = self.left_sub[trav]
            while node.size != 0:
                if index < begin:
                    trav += 1
                else:
                    index -= begin
                    trav += node.size + 1
                begin >>= 1
                node = self.left_sub[trav]
            return node.val

        else:
            return self.right_sub.get(index - self.left_size)

    def get_range(self, start: int, end: int):
        if start == end:
            return self.get(start)
        forgive = False
        if end == self.size - 1:
            if start == 0:
                return self.root
            forgive = True
        if start & 1 != 0:
            raise ValueError("start must be even")
        if end & 1 == 0 and not forgive:
            raise ValueError("end must be odd")
        if end <= start:
            raise ValueError("end must be greater than start")
        if end > self.size:
            raise ValueError("end must be less than or equal to size")
        if start < 0:
            raise ValueError("start must be non-negative")
        dist = end - start
        if dist & (dist + 1) != 0 and not forgive:
            raise ValueError("range size must be a power of two")

        if start < self.left_size:
            begin = self.left_size >> 1
            trav_s = 0
            trav_e = 0
            node_s = self.left_sub[trav_s]
            node_e = self.left_sub[trav_e]

            while node_s.size != 0 and node_e.size != 0:
                left_s = (start < begin)
                left_e = (end < begin)

                if left_s != left_e:
                    return self.left_sub[trav_s].val

                if left_s:
                    trav_s += 1
                    trav_e += 1
                else:
                    start -= begin
                    end -= begin
                    trav_s += node_s.size + 1
                    trav_e += node_e.size + 1

                begin >>= 1
                node_s = self.left_sub[trav_s]
                node_e = self.left_sub[trav_e]

            return self.left_sub[trav_s - 1].val

        else:
            return self.right_sub.get_range(start - self.left_size, end - self.left_size)

    def get_sib(self, index: int):
        if index >= self.size:
            return None
        res = []
        if index < self.left_size:
            begin = self.left_size >> 1
            trav = 0
            node = self.left_sub[trav]
            while node.size != 0:
                left = False
                if index < begin:
                    other = trav + node.size + 1
                    trav += 1
                else:
                    index -= begin
                    other = trav + 1
                    trav += node.size + 1
                    left = True
                begin >>= 1
                node = self.left_sub[trav]
                res.append((self.left_sub[other].val, left))
            return [(self.right_sub.root, False)] + res if (self.right_size > 0) else res

        else:
            right = self.right_sub.get_sib(index - self.left_size)
            return [(self.left_sub[0].val, True)] + (right if right is not None else [])

if __name__ == "__main__":

    def update(left: str, right: str) -> object:
        left_val = left if left is not None else ''
        right_val = right if right  else ''
        print("Updating root with left:", left_val, "and right:", right_val)
        return "".join(left_val + right_val)

    p = PerfectTree(update)
    for i in range(11):
        p.add(f"{i}")
        print(f"After adding val{i}: size={p.size}, root={p.root}")
        print(p.left_sub)

    for i in range(10):
        val = p.get(i)
        print(f"Value at index {i}: {val}")
        sib = p.get_sib(i)
        print(f"Siblings at index {i}: {sib}")

    val = p.get_range(8, 10)
    print(f"Range at index {(8, 10)}: {val}")


    def _test_sizes_1_to_6():
        for target_size in range(1, 7):
            print("=" * 40)
            print(f"Creating tree of size={target_size}")
            p_ = PerfectTree(update)

            # add values "0", "1", ...
            for i_ in range(target_size):
                p_.add(str(i_))

            print(f"Tree size={p_.size}, root={p_.root}")

            # print all siblings
            for idx in range(p_.size):
                sib_ = p_.get_sib(idx)
                print(f"index {idx} -> sibs: {sib_}")
            print()
    _test_sizes_1_to_6()
