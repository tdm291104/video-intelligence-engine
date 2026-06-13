"""
Mock Seed 2.0 responses for testing — no real API calls needed.
Scenario: TikTok livestream ~4 minutes, Vietnamese host selling clothes.
"""
from typing import List, Dict, Any

MOCK_CHUNKS: List[Dict[str, Any]] = [
    {
        "chunk_id": "vid001_chunk_0000",
        "video_id": "vid001",
        "start_sec": 0,
        "end_sec": 30,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0000_start.jpg",
            "storage/keyframes/vid001_chunk_0000_mid.jpg",
            "storage/keyframes/vid001_chunk_0000_end.jpg",
        ],
        "seed_output": {
            "transcript": "Chào mừng các bạn đến với livestream hôm nay! Hôm nay mình có rất nhiều sản phẩm mới cho các bạn.",
            "transcript_en": "Welcome everyone to today's livestream! Today I have many new products for you.",
            "language": "vi",
            "scene_description": "Host đứng trước màn hình xanh, mặc áo trắng, vẫy tay chào khán giả. Background có logo cửa hàng.",
            "products": [],
            "on_screen_text": [
                {"text": "WELCOME", "category": "promotion"},
                {"text": "FOLLOW để nhận ưu đãi", "category": "promotion"},
            ],
            "audio_events": [],
            "energy_level": 4,
            "emotion": "calm",
            "host_claims": [],
            "compliance_flags": [],
        },
    },
    {
        "chunk_id": "vid001_chunk_0001",
        "video_id": "vid001",
        "start_sec": 25,
        "end_sec": 55,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0001_start.jpg",
            "storage/keyframes/vid001_chunk_0001_mid.jpg",
            "storage/keyframes/vid001_chunk_0001_end.jpg",
        ],
        "seed_output": {
            "transcript": "Đây là áo thun trắng basic của mình nè. Chất liệu cotton 100%, mặc rất thoải mái. Các bạn xem mình demo nha.",
            "transcript_en": "This is my basic white t-shirt. 100% cotton material, very comfortable. Watch me demo it.",
            "language": "vi",
            "scene_description": "Host cầm áo thun trắng, giơ lên show cho camera. Áo có logo nhỏ ở ngực.",
            "products": [
                {
                    "name": "Áo thun trắng basic",
                    "action": "demo",
                    "price": None,
                    "visible_in_frame": True,
                    "confidence": 0.95,
                }
            ],
            "on_screen_text": [
                {"text": "ÁO THUN TRẮNG BASIC", "category": "promotion"},
                {"text": "Cotton 100%", "category": "disclaimer"},
            ],
            "audio_events": [{"event": "host_peak", "offset_sec": 18.3}],
            "energy_level": 6,
            "emotion": "excited",
            "host_claims": ["chất liệu cotton 100%"],
            "compliance_flags": [],
        },
    },
    {
        "chunk_id": "vid001_chunk_0002",
        "video_id": "vid001",
        "start_sec": 50,
        "end_sec": 80,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0002_start.jpg",
            "storage/keyframes/vid001_chunk_0002_mid.jpg",
            "storage/keyframes/vid001_chunk_0002_end.jpg",
        ],
        "seed_output": {
            "transcript": "Giá hôm nay chỉ 299 nghìn thôi nha! FREE SHIP toàn quốc. Còn 10 giây thôi, mau mau đặt hàng!",
            "transcript_en": "Price today only 299k! FREE SHIPPING nationwide. Only 10 seconds left, order quickly!",
            "language": "vi",
            "scene_description": "Màn hình hiện bảng giá 299.000đ, đồng hồ đếm ngược 10 giây, host chỉ vào màn hình.",
            "products": [
                {
                    "name": "Áo thun trắng basic",
                    "action": "price_shown",
                    "price": 299000,
                    "visible_in_frame": True,
                    "confidence": 0.98,
                }
            ],
            "on_screen_text": [
                {"text": "299.000đ", "category": "price"},
                {"text": "FREE SHIP", "category": "promotion"},
                {"text": "10", "category": "countdown"},
            ],
            "audio_events": [
                {"event": "countdown", "offset_sec": 5.0},
                {"event": "order_sound", "offset_sec": 22.1},
            ],
            "energy_level": 9,
            "emotion": "urgent",
            "host_claims": ["free ship toàn quốc"],
            "compliance_flags": [],
        },
    },
    {
        "chunk_id": "vid001_chunk_0003",
        "video_id": "vid001",
        "start_sec": 75,
        "end_sec": 105,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0003_start.jpg",
            "storage/keyframes/vid001_chunk_0003_mid.jpg",
            "storage/keyframes/vid001_chunk_0003_end.jpg",
        ],
        "seed_output": {
            "transcript": "Mình cam kết chính hãng 100% nha các bạn. Hàng nhập khẩu trực tiếp từ nhà máy, không qua trung gian.",
            "transcript_en": "I guarantee 100% authentic. Goods imported directly from factory, no middleman.",
            "language": "vi",
            "scene_description": "Host cầm sản phẩm, nói chuyện trực tiếp với camera. Không có giấy tờ hay certificate nào xuất hiện.",
            "products": [
                {
                    "name": "Áo thun trắng basic",
                    "action": "mention",
                    "price": None,
                    "visible_in_frame": True,
                    "confidence": 0.87,
                }
            ],
            "on_screen_text": [],
            "audio_events": [],
            "energy_level": 7,
            "emotion": "calm",
            "host_claims": ["cam kết chính hãng", "nhập khẩu trực tiếp từ nhà máy"],
            "compliance_flags": ["possible_unverified_claim"],
        },
    },
    {
        "chunk_id": "vid001_chunk_0004",
        "video_id": "vid001",
        "start_sec": 100,
        "end_sec": 130,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0004_start.jpg",
            "storage/keyframes/vid001_chunk_0004_mid.jpg",
            "storage/keyframes/vid001_chunk_0004_end.jpg",
        ],
        "seed_output": {
            "transcript": "Khách hỏi size nha. Size M vừa người 55-60kg, size L vừa người 60-70kg. Mình mặc size M này nè.",
            "transcript_en": "Customer asks about size. Size M fits 55-60kg, size L fits 60-70kg. I'm wearing size M here.",
            "language": "vi",
            "scene_description": "Host đọc comment từ màn hình, trả lời câu hỏi về size. Áo thun trắng vẫn hiển thị.",
            "products": [
                {
                    "name": "Áo thun trắng basic",
                    "action": "mention",
                    "price": None,
                    "visible_in_frame": True,
                    "confidence": 0.82,
                }
            ],
            "on_screen_text": [
                {"text": "M: 55-60kg | L: 60-70kg", "category": "disclaimer"}
            ],
            "audio_events": [],
            "energy_level": 5,
            "emotion": "calm",
            "host_claims": [],
            "compliance_flags": [],
        },
    },
    {
        "chunk_id": "vid001_chunk_0005",
        "video_id": "vid001",
        "start_sec": 125,
        "end_sec": 155,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0005_start.jpg",
            "storage/keyframes/vid001_chunk_0005_mid.jpg",
            "storage/keyframes/vid001_chunk_0005_end.jpg",
        ],
        "seed_output": {
            "transcript": "Okey, bây giờ mình chuyển sang sản phẩm tiếp theo nha. Đây là quần jean xanh, model mới nhất mùa này.",
            "transcript_en": "Okay, now let's move to the next product. This is the blue jeans, latest model this season.",
            "language": "vi",
            "scene_description": "Host đặt áo thun xuống, lấy quần jean xanh ra, giơ lên camera. Màu xanh đậm, dáng slim fit.",
            "products": [
                {
                    "name": "Quần jean xanh slim fit",
                    "action": "demo",
                    "price": None,
                    "visible_in_frame": True,
                    "confidence": 0.93,
                }
            ],
            "on_screen_text": [
                {"text": "QUẦN JEAN XANH", "category": "promotion"},
                {"text": "NEW ARRIVAL", "category": "promotion"},
            ],
            "audio_events": [{"event": "host_peak", "offset_sec": 12.7}],
            "energy_level": 6,
            "emotion": "excited",
            "host_claims": ["model mới nhất mùa này"],
            "compliance_flags": [],
        },
    },
    {
        "chunk_id": "vid001_chunk_0006",
        "video_id": "vid001",
        "start_sec": 150,
        "end_sec": 180,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0006_start.jpg",
            "storage/keyframes/vid001_chunk_0006_mid.jpg",
            "storage/keyframes/vid001_chunk_0006_end.jpg",
        ],
        "seed_output": {
            "transcript": "Quần này mình bán 450k nhưng ngoài shop đối thủ bán 600k. Chất jean dày, không bai không nhăn sau khi giặt.",
            "transcript_en": "These jeans I sell for 450k but competitor shops sell for 600k. Thick denim, won't stretch or wrinkle after washing.",
            "language": "vi",
            "scene_description": "Màn hình so sánh giá: shop mình 450k vs đối thủ 600k. Host cầm quần demo chất liệu.",
            "products": [
                {
                    "name": "Quần jean xanh slim fit",
                    "action": "compare",
                    "price": 450000,
                    "visible_in_frame": True,
                    "confidence": 0.96,
                }
            ],
            "on_screen_text": [
                {"text": "450.000đ", "category": "price"},
                {"text": "Đối thủ: 600.000đ", "category": "price"},
            ],
            "audio_events": [],
            "energy_level": 7,
            "emotion": "excited",
            "host_claims": ["ngoài shop đối thủ bán 600k", "không bai không nhăn sau khi giặt"],
            "compliance_flags": [],
        },
    },
    {
        "chunk_id": "vid001_chunk_0007",
        "video_id": "vid001",
        "start_sec": 175,
        "end_sec": 205,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0007_start.jpg",
            "storage/keyframes/vid001_chunk_0007_mid.jpg",
            "storage/keyframes/vid001_chunk_0007_end.jpg",
        ],
        "seed_output": {
            "transcript": "Shop mình là số 1 thị trường quần jean ở Việt Nam nha các bạn. Không ai bán rẻ hơn, chất hơn mình đâu!",
            "transcript_en": "My shop is number 1 in the Vietnam jeans market. Nobody sells cheaper or better quality than me!",
            "language": "vi",
            "scene_description": "Host chỉ vào camera tự tin, không có banner, certificate hay citation nào xuất hiện.",
            "products": [
                {
                    "name": "Quần jean xanh slim fit",
                    "action": "mention",
                    "price": None,
                    "visible_in_frame": False,
                    "confidence": 0.78,
                }
            ],
            "on_screen_text": [],
            "audio_events": [],
            "energy_level": 8,
            "emotion": "excited",
            "host_claims": ["số 1 thị trường quần jean", "không ai bán rẻ hơn"],
            "compliance_flags": ["possible_unverified_claim"],
        },
    },
    {
        "chunk_id": "vid001_chunk_0008",
        "video_id": "vid001",
        "start_sec": 200,
        "end_sec": 230,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0008_start.jpg",
            "storage/keyframes/vid001_chunk_0008_mid.jpg",
            "storage/keyframes/vid001_chunk_0008_end.jpg",
        ],
        "seed_output": {
            "transcript": "Ồ đơn hàng vào ào ào luôn! 50 đơn rồi nha! Cảm ơn các bạn ủng hộ! Còn 5 phút thôi, nhanh lên!",
            "transcript_en": "Oh orders are flooding in! 50 orders already! Thank you for your support! Only 5 minutes left, hurry up!",
            "language": "mixed",
            "scene_description": "Màn hình hiện số đơn hàng tăng nhanh. Host nhảy múa, vỗ tay, rất phấn khích.",
            "products": [
                {
                    "name": "Quần jean xanh slim fit",
                    "action": "price_shown",
                    "price": 450000,
                    "visible_in_frame": True,
                    "confidence": 0.91,
                }
            ],
            "on_screen_text": [
                {"text": "50 ĐƠN", "category": "promotion"},
                {"text": "450.000đ", "category": "price"},
                {"text": "CÒN 5 PHÚT", "category": "countdown"},
            ],
            "audio_events": [
                {"event": "applause", "offset_sec": 3.2},
                {"event": "chat_cheer", "offset_sec": 8.5},
                {"event": "order_sound", "offset_sec": 15.0},
                {"event": "host_peak", "offset_sec": 20.3},
            ],
            "energy_level": 10,
            "emotion": "excited",
            "host_claims": [],
            "compliance_flags": [],
        },
    },
    {
        "chunk_id": "vid001_chunk_0009",
        "video_id": "vid001",
        "start_sec": 225,
        "end_sec": 250,
        "keyframe_paths": [
            "storage/keyframes/vid001_chunk_0009_start.jpg",
            "storage/keyframes/vid001_chunk_0009_mid.jpg",
            "storage/keyframes/vid001_chunk_0009_end.jpg",
        ],
        "seed_output": {
            "transcript": "Cảm ơn các bạn rất nhiều nha! Hẹn gặp lại lúc 8 giờ tối ngày mai. Nhớ bấm follow để không bỏ lỡ.",
            "transcript_en": "Thank you all so much! See you again at 8pm tomorrow. Remember to follow so you don't miss out.",
            "language": "vi",
            "scene_description": "Host vẫy tay chào tạm biệt, màn hình hiện thông báo buổi stream tiếp theo.",
            "products": [],
            "on_screen_text": [
                {"text": "HẸN GẶP LẠI 8PM NGÀY MAI", "category": "promotion"},
                {"text": "FOLLOW ngay!", "category": "promotion"},
            ],
            "audio_events": [],
            "energy_level": 5,
            "emotion": "calm",
            "host_claims": [],
            "compliance_flags": [],
        },
    },
]


def get_mock_chunk(chunk_id: str) -> Dict[str, Any]:
    """Lấy một chunk theo chunk_id."""
    for chunk in MOCK_CHUNKS:
        if chunk["chunk_id"] == chunk_id:
            return chunk
    raise KeyError(f"Không tìm thấy chunk: {chunk_id}")


def get_mock_chunks_for_video(video_id: str) -> List[Dict[str, Any]]:
    """Lấy tất cả chunks của một video."""
    return [c for c in MOCK_CHUNKS if c["video_id"] == video_id]
