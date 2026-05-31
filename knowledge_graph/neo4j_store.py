from neo4j import GraphDatabase
from typing import List, Dict, Optional, Tuple
import networkx as nx
from functools import lru_cache


class Neo4jStore:
    def __init__(self, uri: str, user: str, password: str):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self._verify_connection()
        self._ensure_indexes()

    def _verify_connection(self):
        try:
            self.driver.verify_connectivity()
        except Exception as e:
            print(f"[Neo4j] 连接警告: {e}")

    def _ensure_indexes(self):
        with self.driver.session() as session:
            session.execute_write(self._create_all_indexes)

    @staticmethod
    def _create_all_indexes(tx):
        indexes = [
            ("Article", "id"),
            ("Article", "name"),
            ("Person", "name"),
            ("Tag", "name"),
            ("Technology", "name"),
            ("Framework", "name"),
            ("Language", "name"),
            ("Organization", "name"),
            ("Location", "name"),
            ("Product", "name"),
            ("ExternalLink", "name"),
            ("Entity", "name"),
        ]
        
        for label, property_name in indexes:
            try:
                tx.run(f"""
                    CREATE INDEX IF NOT EXISTS idx_{label.lower()}_{property_name}
                    FOR (n:{label})
                    ON (n.{property_name})
                """)
            except Exception:
                pass

        try:
            tx.run("CREATE FULLTEXT INDEX IF NOT EXISTS fulltext_node_names FOR (n) ON EACH [n.name]")
        except Exception:
            pass

    def close(self):
        self.driver.close()

    def clear_database(self):
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")

    def create_indexes(self):
        self._ensure_indexes()

    @lru_cache(maxsize=128)
    def _get_node_label(self, node_type: str) -> str:
        type_mapping = {
            'Article': 'Article',
            'Person': 'Person',
            '人物': 'Person',
            'Tag': 'Tag',
            '技术': 'Technology',
            '框架': 'Framework',
            '编程语言': 'Language',
            '组织': 'Organization',
            '地点': 'Location',
            '产品': 'Product',
            'ExternalLink': 'ExternalLink',
            'Unknown': 'Entity'
        }
        return type_mapping.get(node_type, 'Entity')

    def import_graph(self, G: nx.DiGraph, batch_size: int = 100):
        nodes = list(G.nodes(data=True))
        edges = list(G.edges(data=True))
        
        with self.driver.session() as session:
            for i in range(0, len(nodes), batch_size):
                batch = nodes[i:i + batch_size]
                session.execute_write(self._create_nodes_batch, batch)
            
            for i in range(0, len(edges), batch_size):
                batch = edges[i:i + batch_size]
                session.execute_write(self._create_relationships_batch, batch)

    @staticmethod
    def _create_nodes_batch(tx, nodes_batch: List[Tuple]):
        query = """
        UNWIND $nodes AS node
        CALL {
            WITH node
            MERGE (n {name: node.name})
            SET n.type = node.type,
                n.id = node.id
        } IN TRANSACTIONS OF 100 ROWS
        """
        nodes_data = []
        for name, data in nodes_batch:
            node_type = data.get('type', 'Unknown')
            nodes_data.append({
                'name': name,
                'type': node_type,
                'id': data.get('id', '')
            })
        tx.run(query, nodes=nodes_data)

    @staticmethod
    def _create_relationships_batch(tx, edges_batch: List[Tuple]):
        query = """
        UNWIND $edges AS edge
        CALL {
            WITH edge
            MATCH (a {name: edge.from_name})
            MATCH (b {name: edge.to_name})
            MERGE (a)-[r {relation: edge.relation}]->(b)
        } IN TRANSACTIONS OF 100 ROWS
        """
        edges_data = []
        for u, v, data in edges_batch:
            relation = data.get('relation', 'RELATED_TO')
            edges_data.append({
                'from_name': u,
                'to_name': v,
                'relation': relation
            })
        tx.run(query, edges=edges_data)

    @staticmethod
    def _create_node(tx, name: str, label: str, node_type: str, node_id: str):
        query = f"""
        MERGE (n:{label} {{name: $name}})
        SET n.type = $node_type,
            n.id = $node_id
        RETURN n
        """
        tx.run(query, name=name, node_type=node_type, node_id=node_id)

    @staticmethod
    def _create_relationship(tx, from_name: str, to_name: str, from_label: str, to_label: str, relation: str):
        relation_type = relation.upper().replace(' ', '_').replace('-', '_')
        query = f"""
        MATCH (a:{from_label} {{name: $from_name}})
        MATCH (b:{to_label} {{name: $to_name}})
        MERGE (a)-[r:{relation_type}]->(b)
        SET r.relation = $relation
        RETURN r
        """
        tx.run(query, from_name=from_name, to_name=to_name, relation=relation)

    def execute_cypher(self, query: str, params: Optional[Dict] = None) -> List[Dict]:
        with self.driver.session() as session:
            result = session.run(query, params or {})
            return [dict(record) for record in result]

    def get_graph_data(self, limit: int = 1000) -> Dict:
        query = """
        MATCH (n)-[r]->(m)
        USING INDEX n:Article(name)
        USING INDEX m:Article(name)
        RETURN n, r, m
        LIMIT $limit
        """
        results = self.execute_cypher(query, {'limit': limit})
        
        nodes = {}
        links = []
        
        for record in results:
            n = record['n']
            m = record['m']
            r = record['r']
            
            n_name = n.get('name', '')
            m_name = m.get('name', '')
            
            if n_name and n_name not in nodes:
                nodes[n_name] = {
                    'id': n_name,
                    'name': n_name,
                    'type': n.get('type', 'Unknown'),
                    'group': self._get_group_by_type(n.get('type', 'Unknown'))
                }
            
            if m_name and m_name not in nodes:
                nodes[m_name] = {
                    'id': m_name,
                    'name': m_name,
                    'type': m.get('type', 'Unknown'),
                    'group': self._get_group_by_type(m.get('type', 'Unknown'))
                }
            
            if n_name and m_name:
                links.append({
                    'source': n_name,
                    'target': m_name,
                    'relation': r.get('relation', 'related_to'),
                    'value': 1
                })
        
        return {'nodes': list(nodes.values()), 'links': links}

    def _get_group_by_type(self, entity_type: str) -> int:
        type_groups = {
            'Article': 1,
            'Person': 2,
            '人物': 2,
            'Tag': 3,
            '技术': 4,
            '框架': 5,
            '编程语言': 6,
            '组织': 7,
            '地点': 8,
            '产品': 9,
            'ExternalLink': 10,
            'Unknown': 0
        }
        return type_groups.get(entity_type, 0)

    def get_author_articles(self, author_name: str) -> List[Dict]:
        query = """
        MATCH (p:Person {name: $author_name})-[:撰写]->(a:Article)
        USING INDEX p:Person(name)
        RETURN a.name AS title, a.id AS article_id
        ORDER BY a.name
        """
        results = self.execute_cypher(query, {'author_name': author_name})
        return [{'title': r['title'], 'article_id': r['article_id']} for r in results]

    def get_node_neighbors(self, node_name: str, depth: int = 1) -> Dict:
        query = """
        MATCH path = (n)-[*1..$depth]-(m)
        WHERE n.name = $node_name
        RETURN nodes(path) AS nodes, relationships(path) AS rels
        LIMIT 100
        """
        results = self.execute_cypher(query, {'node_name': node_name, 'depth': depth})
        
        nodes = {}
        links = []
        
        for record in results:
            for node in record['nodes']:
                node_name = node.get('name', '')
                if node_name and node_name not in nodes:
                    nodes[node_name] = {
                        'id': node_name,
                        'name': node_name,
                        'type': node.get('type', 'Unknown'),
                        'group': self._get_group_by_type(node.get('type', 'Unknown'))
                    }
            
            for rel in record['rels']:
                start_node = rel.nodes[0]
                end_node = rel.nodes[1]
                start_name = start_node.get('name', '')
                end_name = end_node.get('name', '')
                if start_name and end_name:
                    links.append({
                        'source': start_name,
                        'target': end_name,
                        'relation': rel.get('relation', 'related_to'),
                        'value': 1
                    })
        
        return {'nodes': list(nodes.values()), 'links': links}

    def search_nodes(self, keyword: str, limit: int = 50) -> List[Dict]:
        query = """
        CALL db.index.fulltext.queryNodes('fulltext_node_names', $keyword)
        YIELD node, score
        RETURN node, score
        ORDER BY score DESC
        LIMIT $limit
        """
        try:
            results = self.execute_cypher(query, {'keyword': f'*{keyword}*', 'limit': limit})
            return [dict(r['node']) for r in results]
        except Exception:
            query = """
            MATCH (n)
            WHERE toLower(n.name) CONTAINS toLower($keyword)
            RETURN n
            LIMIT $limit
            """
            results = self.execute_cypher(query, {'keyword': keyword, 'limit': limit})
            return [dict(r['n']) for r in results]

    def get_statistics(self) -> Dict:
        node_count_query = "MATCH (n) RETURN count(n) AS count"
        edge_count_query = "MATCH ()-->() RETURN count(*) AS count"
        node_type_query = """
        MATCH (n)
        RETURN n.type AS type, count(n) AS count
        ORDER BY count DESC
        """
        relation_type_query = """
        MATCH ()-[r]->()
        RETURN type(r) AS relation, count(r) AS count
        ORDER BY count DESC
        LIMIT 10
        """
        
        node_count = self.execute_cypher(node_count_query)[0]['count']
        edge_count = self.execute_cypher(edge_count_query)[0]['count']
        node_types = self.execute_cypher(node_type_query)
        relation_types = self.execute_cypher(relation_type_query)
        
        return {
            'node_count': node_count,
            'edge_count': edge_count,
            'node_types': [{'type': t['type'], 'count': t['count']} for t in node_types],
            'relation_types': [{'relation': r['relation'], 'count': r['count']} for r in relation_types]
        }

    def import_articles(self, articles: List[Dict], entity_extractor) -> Tuple[int, int]:
        G = entity_extractor.build_knowledge_graph(articles)
        self.import_graph(G)
        return G.number_of_nodes(), G.number_of_edges()

    def explain_query(self, query: str, params: Optional[Dict] = None) -> Dict:
        explain_query = f"EXPLAIN {query}"
        results = self.execute_cypher(explain_query, params or {})
        return {'plan': results} if results else {}
