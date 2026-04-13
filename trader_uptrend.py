from typing import List, Dict, Any

try:
    from datamodel import OrderDepth, TradingState, Order
except ModuleNotFoundError:
    try:
        from prosperity4bt.datamodel import OrderDepth, TradingState, Order
    except ModuleNotFoundError:
        # Fallback para backtesters que no exponen ningún datamodel compatible.
        OrderDepth = Any
        TradingState = Any

        class Order:
            def __init__(self, symbol: str, price: int, quantity: int):
                self.symbol = symbol
                self.price = price
                self.quantity = quantity

class Trader:
    """
    Trader que detecta tendencias alcistas y compra en oportunidades.
    Estrategia: Compra cuando detecta movimiento alcista + spread favorable
    """
    
    def __init__(self):
        self.price_history: Dict[str, List[float]] = {}
        self.max_history = 20
        self.position: Dict[str, int] = {}
        
    def calculate_sma(self, prices: List[float], period: int = 3) -> float:
        """Calcula SMA (Simple Moving Average)"""
        if not prices or len(prices) < period:
            return prices[-1] if prices else 0
        return sum(prices[-period:]) / period
    
    def is_uptrend(self, prices: List[float]) -> bool:
        """Detecta tendencia alcista"""
        if len(prices) < 3:
            return False
        return prices[-1] > prices[-2] > prices[-3]
    
    def run(self, state: TradingState):
        """Estrategia: Compra en uptrend, vende en downtrend"""
        
        result = {}
        
        for product in state.order_depths:
            order_depth: OrderDepth = state.order_depths[product]
            orders: List[Order] = []
            
            # Inicializar
            if product not in self.price_history:
                self.price_history[product] = []
                self.position[product] = 0
            
            # Calcular mid price
            if len(order_depth.sell_orders) > 0 and len(order_depth.buy_orders) > 0:
                best_ask = min(order_depth.sell_orders.keys())
                best_bid = max(order_depth.buy_orders.keys())
                mid_price = (best_ask + best_bid) / 2
            else:
                mid_price = 10000 if product == "EMERALDS" else 5000
            
            # Agregar al historial
            self.price_history[product].append(mid_price)
            if len(self.price_history[product]) > self.max_history:
                self.price_history[product].pop(0)
            
            # Analizar tendencia
            uptrend = self.is_uptrend(self.price_history[product])
            
            # COMPRAR si hay uptrend y hay ask disponible
            if uptrend and len(order_depth.sell_orders) > 0:
                best_ask = min(order_depth.sell_orders.keys())
                ask_volume = order_depth.sell_orders[best_ask]
                
                # Compra si no superamos posición límite (máx 10 por orden)
                if self.position[product] < 20:
                    # Limita volumen máximo por orden a 10 unidades
                    buy_amount = min(-ask_volume, -10, -(20 - self.position[product]))
                    if buy_amount < 0:  # Solo agrega si es una orden válida
                        orders.append(Order(product, best_ask, buy_amount))
                        self.position[product] -= buy_amount
            
            # VENDER si no hay uptrend y hay bid disponible
            if not uptrend and len(order_depth.buy_orders) > 0 and self.position[product] > 0:
                best_bid = max(order_depth.buy_orders.keys())
                bid_volume = order_depth.buy_orders[best_bid]
                
                # Vende máx 10 unidades por orden
                sell_amount = min(bid_volume, self.position[product], 10)
                if sell_amount > 0:
                    orders.append(Order(product, best_bid, -sell_amount))
                    self.position[product] -= sell_amount
            
            result[product] = orders
        
        # Estado del trader (string simple)
        traderData = "ACTIVE"
        conversions = 1
        
        return result, conversions, traderData
