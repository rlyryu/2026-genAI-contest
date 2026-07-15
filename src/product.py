# 실제로 만들어지는 상품(주문된 물건)을 나타내는 파일입니다.

import os
import sys
import subprocess


class Product:
    """주문이 완료된 후, 실제로 준비되는 상품을 나타내는 클래스"""

    def __init__(self, name, price, image_path=None):
        self.name = name
        self.price = price
        self.is_ready = False
        self.image_path = image_path

    def prepare(self):
        """상품을 준비(제조)하는 메소드"""
        self.is_ready = True
        print(f"[제조 중] {self.name} 준비하고 있습니다...")

    def show_image(self):
        """상품에 연결된 이미지 파일을 별도 창(기본 이미지 뷰어)으로 출력하는 메소드"""
        if not self.image_path or not os.path.exists(self.image_path):
            return

        if sys.platform == "win32":
            os.startfile(self.image_path)
        elif sys.platform == "darwin":
            subprocess.run(["open", self.image_path])
        else:
            subprocess.run(["xdg-open", self.image_path])

    def __str__(self):
        status = "완료" if self.is_ready else "준비 중"
        return f"{self.name} - {status}"
