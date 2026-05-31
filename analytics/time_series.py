from datetime import datetime
from typing import List, Dict, Optional
from pymongo.database import Database


class TimeSeriesAnalyzer:
    def __init__(self, db: Database):
        self.db = db
        self.collection = db.articles

    def article_publish_trend(self, interval: str = 'month', start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict]:
        date_format = {
            'day': '%Y-%m-%d',
            'week': '%Y-W%V',
            'month': '%Y-%m',
            'year': '%Y'
        }
        fmt = date_format.get(interval, '%Y-%m')

        match_stage = {}
        if start_date or end_date:
            match_stage['publish_time'] = {}
            if start_date:
                match_stage['publish_time']['$gte'] = start_date
            if end_date:
                match_stage['publish_time']['$lte'] = end_date

        pipeline = []
        if match_stage:
            pipeline.append({'$match': match_stage})

        pipeline.extend([
            {
                '$addFields': {
                    'parsed_date': {
                        '$dateFromString': {
                            'dateString': '$publish_time',
                            'format': '%Y-%m-%d',
                            'onError': None
                        }
                    }
                }
            },
            {'$match': {'parsed_date': {'$ne': None}}},
            {
                '$group': {
                    '_id': {
                        '$dateToString': {
                            'format': fmt,
                            'date': '$parsed_date'
                        }
                    },
                    'count': {'$sum': 1},
                    'authors': {'$addToSet': '$author'},
                    'tags': {'$push': '$tags'}
                }
            },
            {
                '$project': {
                    'period': '$_id',
                    'count': 1,
                    'author_count': {'$size': '$authors'},
                    'top_tags': {
                        '$slice': [
                            {'$reverseArray': {
                                '$sortArray': {
                                    'input': {
                                        '$reduce': {
                                            'input': '$tags',
                                            'initialValue': [],
                                            'in': {'$concatArrays': ['$$value', '$$this']}
                                        }
                                    },
                                    'sortBy': {'count': -1}
                                }
                            }},
                            5
                        ]
                    },
                    '_id': 0
                }
            },
            {'$sort': {'period': 1}}
        ])

        results = list(self.collection.aggregate(pipeline))
        
        tag_counts = self._compute_tag_counts(results)
        for r in results:
            r['top_tags'] = tag_counts.get(r['period'], [])

        return results

    def author_activity_heatmap(self, year: Optional[int] = None) -> Dict:
        current_year = year or datetime.utcnow().year
        
        pipeline = [
            {
                '$addFields': {
                    'parsed_date': {
                        '$dateFromString': {
                            'dateString': '$publish_time',
                            'format': '%Y-%m-%d',
                            'onError': None
                        }
                    }
                }
            },
            {
                '$match': {
                    'parsed_date': {'$ne': None},
                    'author': {'$ne': None, '$ne': ''},
                    '$expr': {'$eq': [{'$year': '$parsed_date'}, current_year]}
                }
            },
            {
                '$group': {
                    '_id': {
                        'author': '$author',
                        'month': {'$month': '$parsed_date'}
                    },
                    'count': {'$sum': 1}
                }
            },
            {
                '$group': {
                    '_id': '$_id.author',
                    'months': {
                        '$push': {
                            'month': '$_id.month',
                            'count': '$count'
                        }
                    },
                    'total': {'$sum': '$count'}
                }
            },
            {'$sort': {'total': -1}},
            {'$limit': 50}
        ]

        results = list(self.collection.aggregate(pipeline))
        
        authors = []
        heatmap_data = []
        max_count = 0
        
        for i, author in enumerate(results):
            author_name = author['_id']
            authors.append(author_name)
            for month_data in author['months']:
                month = month_data['month']
                count = month_data['count']
                heatmap_data.append([i, month - 1, count])
                max_count = max(max_count, count)

        return {
            'authors': authors,
            'months': [f'{m}月' for m in range(1, 13)],
            'data': heatmap_data,
            'max_count': max_count,
            'year': current_year
        }

    def tag_cooccurrence_sankey(self, top_n: int = 20) -> Dict:
        pipeline = [
            {'$unwind': '$tags'},
            {'$match': {'tags': {'$ne': None, '$ne': ''}}},
            {
                '$group': {
                    '_id': '$tags',
                    'count': {'$sum': 1}
                }
            },
            {'$sort': {'count': -1}},
            {'$limit': top_n}
        ]

        top_tags = [r['_id'] for r in self.collection.aggregate(pipeline)]

        cooccurrence_pipeline = [
            {'$match': {'tags': {'$ne': [], '$exists': True}}},
            {'$unwind': '$tags'},
            {'$match': {'tags': {'$in': top_tags}}},
            {
                '$group': {
                    '_id': '$_id',
                    'tags': {'$addToSet': '$tags'}
                }
            },
            {'$match': {'$expr': {'$gte': [{'$size': '$tags'}, 2]}}}
        ]

        article_tags = list(self.collection.aggregate(cooccurrence_pipeline))

        from collections import defaultdict
        cooccurrence = defaultdict(int)
        tag_counts = defaultdict(int)

        for doc in article_tags:
            tags = sorted(doc['tags'])
            for tag in tags:
                tag_counts[tag] += 1
            for i in range(len(tags)):
                for j in range(i + 1, len(tags)):
                    pair = (tags[i], tags[j])
                    cooccurrence[pair] += 1

        nodes = []
        node_map = {}
        for idx, tag in enumerate(top_tags):
            nodes.append({
                'name': tag,
                'value': tag_counts.get(tag, 0)
            })
            node_map[tag] = idx

        links = []
        for (source, target), value in sorted(cooccurrence.items(), key=lambda x: x[1], reverse=True):
            if source in node_map and target in node_map:
                links.append({
                    'source': node_map[source],
                    'target': node_map[target],
                    'value': value,
                    'sourceName': source,
                    'targetName': target
                })

        return {
            'nodes': nodes,
            'links': links
        }

    def _compute_tag_counts(self, results: List[Dict]) -> Dict[str, List[Dict]]:
        pipeline = [
            {'$unwind': '$tags'},
            {'$match': {'tags': {'$ne': None, '$ne': ''}}},
            {
                '$group': {
                    '_id': '$tags',
                    'count': {'$sum': 1}
                }
            },
            {'$sort': {'count': -1}},
            {'$limit': 5}
        ]
        tag_counts = list(self.collection.aggregate(pipeline))
        return {r.get('period', ''): [{'tag': t['_id'], 'count': t['count']} for t in tag_counts] for r in results}

    def overview_statistics(self) -> Dict:
        total_articles = self.collection.count_documents({})
        
        author_pipeline = [
            {'$match': {'author': {'$ne': None, '$ne': ''}}},
            {'$group': {'_id': '$author', 'count': {'$sum': 1}}},
            {'$sort': {'count': -1}},
            {'$limit': 10}
        ]
        top_authors = list(self.collection.aggregate(author_pipeline))

        tag_pipeline = [
            {'$unwind': '$tags'},
            {'$match': {'tags': {'$ne': None, '$ne': ''}}},
            {'$group': {'_id': '$tags', 'count': {'$sum': 1}}},
            {'$sort': {'count': -1}},
            {'$limit': 10}
        ]
        top_tags = list(self.collection.aggregate(tag_pipeline))

        date_range_pipeline = [
            {'$match': {'publish_time': {'$ne': None, '$ne': ''}}},
            {'$sort': {'publish_time': 1}},
            {'$limit': 1}
        ]
        earliest = list(self.collection.aggregate(date_range_pipeline))
        
        date_range_pipeline[-1] = {'$sort': {'publish_time': -1}}
        latest = list(self.collection.aggregate(date_range_pipeline))

        return {
            'total_articles': total_articles,
            'top_authors': [{'author': a['_id'], 'count': a['count']} for a in top_authors],
            'top_tags': [{'tag': t['_id'], 'count': t['count']} for t in top_tags],
            'earliest_article': earliest[0]['publish_time'] if earliest else None,
            'latest_article': latest[0]['publish_time'] if latest else None
        }
