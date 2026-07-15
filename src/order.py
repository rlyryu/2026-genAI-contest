# 주문(입력 받기, 금액 계산)을 담당하는 파일입니다.

from menu import get_all_menu_items
from product import Product


def take_order():
    """사용자에게 주문을 입력받아, 선택한 메뉴 리스트를 반환하는 함수"""
    all_items = get_all_menu_items()
    selected_items = []

    while True:
        answer = input("주문하시겠습니까? (y/n): ")

        if answer == "n":
            break

        if answer != "y":
            print("y 또는 n을 입력해주세요.")
            continue

        for i, item in enumerate(all_items, start=1):
            print(f"{i}. {item}")

        choice = int(input("주문할 메뉴 번호를 입력하세요: "))
        chosen_item = all_items[choice - 1]
        selected_items.append(chosen_item)
        print(f"{chosen_item.name}이(가) 장바구니에 담겼습니다.")

    return selected_items


def calculate_total(selected_items):
    """선택된 메뉴들의 총 금액을 계산하는 함수"""
    total = 0
    for item in selected_items:
        total += item.price
    return total


def prepare_order(selected_items):
    """선택된 메뉴들을 실제 Product 객체로 만들어 준비하는 함수"""
    products = []
    for item in selected_items:
        product = Product(item.name, item.price, item.image_path)
        product.prepare()
        products.append(product)
    return products
