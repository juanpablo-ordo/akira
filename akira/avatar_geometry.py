"""Deterministic procedural rigs, independent of Qt and financial decisions."""
import math
import random

SHAPES = ("Cerebro", "Samoyedo")


def geometry(shape="Cerebro"):
    if shape not in SHAPES:
        raise ValueError("Forma de avatar inválida")
    rng = random.Random(42)
    if shape == "Samoyedo":
        outline = [(-.97,-.04),(-.91,-.26),(-.79,-.43),(-.83,-.91),(-.69,-1.04),(-.35,-.66),(0,-.75),(.35,-.66),(.69,-1.04),(.83,-.91),(.79,-.43),(.91,-.26),(.97,-.04),(.83,.19),(.92,.35),(.66,.32),(.73,.51),(.47,.47),(.35,.70),(0,.91),(-.35,.70),(-.47,.47),(-.73,.51),(-.66,.32),(-.92,.35),(-.83,.19)]
        regions = ((0,-.11,.72,.49,43),(-.62,-.67,.15,.22,9),(.62,-.67,.15,.22,9),(0,.49,.46,.25,18))
    else:
        # Lobed hemispheres with a short stem, matching the supplied brain concept.
        left = [(0,-.73),(-.20,-.86),(-.42,-.88),(-.59,-.76),(-.78,-.73),(-.88,-.51),(-1.0,-.35),(-.96,-.13),(-1.02,.06),(-.85,.27),(-.65,.32),(-.52,.48),(-.29,.46),(-.17,.58),(-.12,.88)]
        outline = left + [(-x,y) for x,y in reversed(left)]
        regions = ((-.40,-.15,.43,.55,38),(.40,-.15,.43,.55,38),(0,.58,.10,.23,7))
    nodes = [(x,y,rng.uniform(-.2,.2),i*.45) for i,(x,y) in enumerate(outline)]
    for cx,cy,rx,ry,n in regions:
        for _ in range(n):
            angle = rng.random()*math.tau
            radius = math.sqrt(rng.random())
            nodes.append((cx+rx*radius*math.cos(angle),cy+ry*radius*math.sin(angle),rng.uniform(-.7,.7),angle))
    edges = {(min(i,(i+1)%len(outline)),max(i,(i+1)%len(outline))) for i in range(len(outline))}
    for i,a in enumerate(nodes):
        near = sorted((sum((a[k]-b[k])**2 for k in range(3)),j) for j,b in enumerate(nodes) if i!=j)[:3]
        for _,j in near:
            edges.add((min(i,j),max(i,j)))
        # Keep small isolated regions (ears or stem) attached to the shared rig.
        if i>=len(outline):
            parent=min(range(i),key=lambda j:sum((a[k]-nodes[j][k])**2 for k in range(3)))
            edges.add((parent,i))
    return nodes, sorted(edges), len(outline)
