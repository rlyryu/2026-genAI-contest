# 실제로 만들어지는 상품(주문된 물건)을 나타내는 파일입니다.


class Product:
    """주문이 완료된 후, 실제로 준비되는 상품을 나타내는 클래스"""

    def __init__(self, name, price):
        self.name = name
        self.price = price
        self.is_ready = False

    def prepare(self):
        """상품을 준비(제조)하는 메소드"""
        self.is_ready = True
        print(f"[제조 중] {self.name} 준비하고 있습니다...")

    def __str__(self):
        status = "완료" if self.is_ready else "준비 중"
        return f"{self.name} - {status}"
