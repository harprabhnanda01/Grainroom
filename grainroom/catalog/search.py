from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from grainroom.catalog.terms import expand_terms, re_tokenize, stem_word, strip_prefixes


class SearchEngine:
    """Hybrid semantic & concept search engine for image collections."""

    def _prepare_document_text(self, img: Dict[str, Any]) -> str:
        """Create a rich searchable text representation of an image record, including stems."""
        raw_parts = [
            img.get("title", ""),
            img.get("caption", ""),
            " ".join(img.get("tags", [])),
            " ".join(img.get("objects", [])),
            " ".join(img.get("dominant_colors", [])),
            img.get("original_filename", ""),
        ]
        # Include version prompts if available
        for v in img.get("versions", []):
            raw_parts.append(v.get("prompt", ""))
            raw_parts.append(v.get("edit_type", ""))

        combined = " ".join(raw_parts).lower()
        words = re_tokenize(combined)
        stems = [stem_word(w) for w in words]
        return combined + " " + " ".join(stems)

    def search(
        self,
        query: str,
        images: List[Dict[str, Any]],
        top_k: int = 24,
        openai_key: Optional[str] = None,
    ) -> List[Tuple[Dict[str, Any], float, List[str]]]:
        """Perform natural language search over image library.

        Returns:
            List of tuples: (image_dict, relevance_score_0_to_1, matched_reasons)
        """
        if not images:
            return []

        clean_query = query.strip().lower()
        if not clean_query:
            # Return all images with neutral score 1.0
            return [(img, 1.0, ["Default order"]) for img in images]

        stripped_query = strip_prefixes(clean_query)
        # 2. Vector search via TF-IDF (local, robust, instant)
        documents = [self._prepare_document_text(img) for img in images]

        # Add query and its stems to corpus
        query_tokens = re_tokenize(f"{clean_query} {stripped_query}")
        query_stems = [stem_word(w) for w in query_tokens]
        query_doc = f"{clean_query} {stripped_query} " + " ".join(query_stems)
        all_texts = documents + [query_doc]

        try:
            vectorizer = TfidfVectorizer(
                ngram_range=(1, 2), stop_words="english", token_pattern=r"(?u)\b\w+\b"
            )
            tfidf_matrix = vectorizer.fit_transform(all_texts)
            doc_vectors = tfidf_matrix[:-1]
            query_vector = tfidf_matrix[-1:]

            cos_scores = cosine_similarity(query_vector, doc_vectors).flatten()
        except Exception as e:
            print(f"TF-IDF vectorizer error: {e}")
            cos_scores = np.zeros(len(images))

        expanded_concepts = expand_terms(clean_query, stripped_query)
        results = []
        for idx, img in enumerate(images):
            tfidf_score = float(cos_scores[idx]) if idx < len(cos_scores) else 0.0

            matched_keywords = []
            bonus = 0.0

            title_lower = img.get("title", "").lower()
            caption_lower = img.get("caption", "").lower()
            tags_lower = [t.lower() for t in img.get("tags", [])]
            objects_lower = [o.lower() for o in img.get("objects", [])]

            title_tokens = set(re_tokenize(title_lower))
            title_stems = set(stem_word(t) for t in title_tokens)
            tag_tokens = set(re_tokenize(" ".join(tags_lower)))
            tag_stems = set(stem_word(t) for t in tag_tokens)
            object_tokens = set(re_tokenize(" ".join(objects_lower)))
            object_stems = set(stem_word(o) for o in object_tokens)
            caption_tokens = set(re_tokenize(caption_lower))
            caption_stems = set(stem_word(c) for c in caption_tokens)

            for term in expanded_concepts:
                if len(term) < 3:
                    continue
                st = stem_word(term)

                # Check title
                if term in title_tokens or st in title_stems or term in title_lower:
                    bonus += 0.35
                    matched_keywords.append(f"Title: '{term}'")

                # Check tags
                if term in tag_tokens or st in tag_stems or any(term in t for t in tags_lower):
                    bonus += 0.25
                    matched_keywords.append(f"Tag: #{term}")

                # Check objects
                if (
                    term in object_tokens
                    or st in object_stems
                    or any(term in o for o in objects_lower)
                ):
                    bonus += 0.20
                    matched_keywords.append(f"Object: {term}")

                # Check caption
                if term in caption_tokens or st in caption_stems or term in caption_lower:
                    bonus += 0.15
                    matched_keywords.append(f"Caption: '{term}'")

            # Final normalized composite score
            composite_score = min(1.0, (tfidf_score * 0.6) + min(0.6, bonus))

            # If user explicitly searched and image has positive match
            if composite_score > 0.05 or not clean_query:
                reasons = list(dict.fromkeys(matched_keywords))[:3]
                if not reasons and composite_score > 0.1:
                    reasons = [f"Semantic match ({int(composite_score * 100)}%)"]
                results.append((img, round(composite_score, 3), reasons))

        # Sort by score descending
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]
