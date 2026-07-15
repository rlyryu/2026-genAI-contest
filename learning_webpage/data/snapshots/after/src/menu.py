# 메뉴에 관련된 클래스를 모아둔 파일입니다.

import os

# 프로젝트 루트의 assets 폴더 경로 (src/menu.py 기준 한 단계 상위 폴더)
ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


class MenuItem:
    """메뉴 하나(이름, 가격)를 나타내는 클래스"""

    def __init__(self, name, price, image_filename=None):
        self.name = name
        self.price = price
        self.image_path = os.path.join(ASSETS_DIR, image_filename) if image_filename else None

    def __str__(self):
        return f"{self.name} ({self.price}원)"


# 커피 메뉴 3종류
coffee_menu = [
    MenuItem("아메리카노", 3000, "americano.jpg"),
    MenuItem("카페 라떼", 3500, "latte.jpg"),
    MenuItem("바닐라 라떼", 4000, "vanila_latte.jpg"),
]

# 케이크 메뉴 3종류
cake_menu = [
    MenuItem("치즈 케이크", 5000),
    MenuItem("초콜릿 케이크", 5500),
    MenuItem("당근 케이크", 6000),
]

# 빵 메뉴 3종류 (별도 모듈 bread_menu.py에서 가져옴)
from bread_menu import bread_menu


def print_menu():
    """전체 메뉴판을 출력하는 함수"""
    print("===== 커피 메뉴 =====")
    for i, item in enumerate(coffee_menu, start=1):
        print(f"{i}. {item}")

    print("===== 케이크 메뉴 =====")
    for i, item in enumerate(cake_menu, start=1):
        print(f"{i}. {item}")

    print("===== 빵 메뉴 =====")
    for i, item in enumerate(bread_menu, start=1):
        print(f"{i}. {item}")


def get_all_menu_items():
    """커피, 케이크, 빵 메뉴를 하나의 리스트로 합쳐서 반환하는 함수"""
    return coffee_menu + cake_menu + bread_menu
