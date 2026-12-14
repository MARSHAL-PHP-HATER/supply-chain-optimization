RETURN gds.version()


CALL gds.graph.drop('reseau', false) YIELD graphName



CALL gds.graph.project('reseau', ['Warehouse', 'Platform'], 'ROUTE_TO')



CALL gds.betweenness.stream('reseau') YIELD nodeId, score
RETURN gds.util.asNode(nodeId).name AS site, round(score, 1) AS betweenness
ORDER BY betweenness DESC LIMIT 10