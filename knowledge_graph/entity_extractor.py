import spacy
import networkx as nx
from typing import List, Dict, Tuple
from collections import defaultdict


class EntityExtractor:
    def __init__(self, model_name: str = 'zh_core_web_sm'):
        self.nlp = spacy.load(model_name)
        self._init_entity_types = {
            'PERSON': '人物',
            'ORG': '组织',
            'GPE': '地点',
            'LOC': '地点',
            'PRODUCT': '产品',
            'EVENT': '事件',
            'WORK_OF_ART': '作品',
            'LANGUAGE': '语言',
            'DATE': '日期',
            'TIME': '时间',
            'PERCENT': '百分比',
            'MONEY': '货币',
            'QUANTITY': '数量',
            'ORDINAL': '序数',
            'CARDINAL': '基数',
            'TECH': '技术',
            'FRAMEWORK': '框架',
            'LANG': '编程语言'
        }

    def extract_entities(self, text: str) -> List[Dict]:
        doc = self.nlp(text[:1000000])
        entities = []
        
        for ent in doc.ents:
            entities.append({
                'text': ent.text,
                'type': self._init_entity_types.get(ent.label_, ent.label_),
                'label': ent.label_,
                'start': ent.start_char,
                'end': ent.end_char
            })
        
        tech_entities = self._extract_tech_entities(text)
        entities.extend(tech_entities)
        
        return entities

    def _extract_tech_entities(self, text: str) -> List[Dict]:
        tech_keywords = {
            'Python': '编程语言',
            'Java': '编程语言',
            'JavaScript': '编程语言',
            'TypeScript': '编程语言',
            'Go': '编程语言',
            'Rust': '编程语言',
            'C++': '编程语言',
            'C#': '编程语言',
            'PHP': '编程语言',
            'Ruby': '编程语言',
            'Scala': '编程语言',
            'Django': '框架',
            'Flask': '框架',
            'Spring': '框架',
            'React': '框架',
            'Vue': '框架',
            'Angular': '框架',
            'Node.js': '框架',
            'Express': '框架',
            'FastAPI': '框架',
            'Scrapy': '框架',
            'TensorFlow': '框架',
            'PyTorch': '框架',
            'Keras': '框架',
            'Redis': '技术',
            'MongoDB': '技术',
            'MySQL': '技术',
            'PostgreSQL': '技术',
            'Neo4j': '技术',
            'Docker': '技术',
            'Kubernetes': '技术',
            'K8s': '技术',
            'Linux': '技术',
            'Git': '技术',
            'AWS': '技术',
            '阿里云': '技术',
            '微服务': '技术',
            '分布式': '技术',
            '机器学习': '技术',
            '深度学习': '技术',
            '人工智能': '技术',
            'AI': '技术',
            'NLP': '技术',
            '区块链': '技术',
            '大数据': '技术',
            '云计算': '技术',
            'DevOps': '技术',
            'CI/CD': '技术'
        }
        
        entities = []
        for keyword, entity_type in tech_keywords.items():
            import re
            pattern = r'\b' + re.escape(keyword) + r'\b'
            for match in re.finditer(pattern, text, re.IGNORECASE):
                entities.append({
                    'text': keyword,
                    'type': entity_type,
                    'label': 'TECH',
                    'start': match.start(),
                    'end': match.end()
                })
        
        return entities

    def extract_relations(self, text: str, entities: List[Dict]) -> List[Tuple]:
        doc = self.nlp(text[:1000000])
        relations = []
        
        relation_patterns = [
            {'pattern': '使用', 'relation': '使用'},
            {'pattern': '基于', 'relation': '基于'},
            {'pattern': '开发', 'relation': '开发'},
            {'pattern': '实现', 'relation': '实现'},
            {'pattern': '包含', 'relation': '包含'},
            {'pattern': '支持', 'relation': '支持'},
            {'pattern': '介绍', 'relation': '介绍'},
            {'pattern': '学习', 'relation': '学习'},
            {'pattern': '研究', 'relation': '研究'},
            {'pattern': '应用', 'relation': '应用'},
            {'pattern': '提出', 'relation': '提出'},
            {'pattern': '构建', 'relation': '构建'},
            {'pattern': '部署', 'relation': '部署'},
            {'pattern': '优化', 'relation': '优化'},
            {'pattern': '集成', 'relation': '集成'},
            {'pattern': '集成', 'relation': '集成'},
        ]
        
        for sent in doc.sents:
            sent_entities = [e for e in entities if e['start'] >= sent.start_char and e['end'] <= sent.end_char]
            
            if len(sent_entities) >= 2:
                for i, ent1 in enumerate(sent_entities[:-1]):
                    for ent2 in sent_entities[i+1:]:
                        relation = self._find_relation_between(sent.text, ent1, ent2, relation_patterns)
                        if relation:
                            relations.append((ent1['text'], ent2['text'], relation))
        
        return relations

    def _find_relation_between(self, sentence: str, ent1: Dict, ent2: Dict, patterns: List[Dict]) -> str:
        for pattern in patterns:
            if pattern['pattern'] in sentence:
                return pattern['relation']
        return '相关'

    def build_knowledge_graph(self, articles: List[Dict]) -> nx.DiGraph:
        G = nx.DiGraph()
        
        for article in articles:
            text = article.get('content', '')
            title = article.get('title', '')
            full_text = f"{title}\n{text}"
            
            entities = self.extract_entities(full_text)
            relations = self.extract_relations(full_text, entities)
            
            article_id = article.get('article_id', '')
            article_title = article.get('title', '')
            
            G.add_node(article_title, type='Article', id=article_id)
            
            author = article.get('author', '')
            if author:
                G.add_node(author, type='Person')
                G.add_edge(author, article_title, relation='撰写')
            
            for tag in article.get('tags', []):
                if tag:
                    G.add_node(tag, type='Tag')
                    G.add_edge(article_title, tag, relation='标签')
            
            for ent in entities:
                if not G.has_node(ent['text']):
                    G.add_node(ent['text'], type=ent['type'])
                G.add_edge(article_title, ent['text'], relation='提及')
            
            for subj, obj, rel in relations:
                if G.has_node(subj) and G.has_node(obj):
                    G.add_edge(subj, obj, relation=rel)
            
            for link in article.get('external_links', []):
                if link:
                    G.add_node(link, type='ExternalLink')
                    G.add_edge(article_title, link, relation='链接到')
        
        return G

    def generate_triples(self, G: nx.DiGraph) -> List[Dict]:
        triples = []
        for u, v, data in G.edges(data=True):
            triples.append({
                'subject': u,
                'predicate': data.get('relation', 'related_to'),
                'object': v
            })
        return triples

    def graph_to_d3_json(self, G: nx.DiGraph) -> Dict:
        nodes = []
        node_ids = set()
        
        for node, data in G.nodes(data=True):
            if node not in node_ids:
                node_ids.add(node)
                nodes.append({
                    'id': node,
                    'name': node,
                    'type': data.get('type', 'Unknown'),
                    'group': self._get_group_by_type(data.get('type', 'Unknown'))
                })
        
        links = []
        for u, v, data in G.edges(data=True):
            links.append({
                'source': u,
                'target': v,
                'relation': data.get('relation', 'related_to'),
                'value': 1
            })
        
        return {'nodes': nodes, 'links': links}

    def _get_group_by_type(self, entity_type: str) -> int:
        type_groups = {
            'Article': 1,
            'Person': 2,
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
