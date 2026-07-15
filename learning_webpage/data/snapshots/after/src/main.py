# 프로그램의 시작점(entry point)입니다.

from menu import print_menu
from order import take_order, calculate_total, prepare_order


def main():
    print("어서오세요! 카페 키오스크입니다.")
    print_menu()

    # 1. 유저 입력으로 주문 받기
    selected_items = take_order()

    if not selected_items:
        print("주문하신 상품이 없습니다. 프로그램을 종료합니다.")
        return

    # 2. 금액 계산 및 출력
    total_price = calculate_total(selected_items)
    print(f"총 결제 금액은 {total_price}원 입니다.")

    # 3. 상품 준비(객체 생성 및 출력)
    products = prepare_order(selected_items)

    print("===== 주문하신 상품이 모두 준비되었습니다 =====")
    for product in products:
        print(product)
        # 4. 상품 이미지가 있으면 별도 창으로 출력
        product.show_image()


if __name__ == "__main__":
    main()
