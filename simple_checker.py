import socket
import logging
from typing import Tuple, Optional

logger = logging.getLogger(__name__)

class SimpleChecker:
    def __init__(self, rcon_host: str, rcon_port: int, rcon_password: str):
        self.rcon_host = rcon_host
        self.rcon_port = rcon_port
        self.rcon_password = rcon_password
        self.rcon_enabled = bool(rcon_host and rcon_port and rcon_password)
        self.logger = logger
    
    def send_rcon_command(self, command: str) -> Optional[str]:
        """Отправляет команду RCON на сервер Minecraft"""
        if not self.rcon_enabled:
            self.logger.warning("RCON отключен, команда не отправлена")
            return None
        
        try:
            # Создаем сокет
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)  # Таймаут 5 секунд
            
            # Подключаемся к серверу
            sock.connect((self.rcon_host, self.rcon_port))
            
            # Отправляем пакет аутентификации
            auth_packet = self._create_rcon_packet(3, self.rcon_password)
            sock.send(auth_packet)
            
            # Получаем ответ на аутентификацию
            auth_response = self._receive_rcon_packet(sock)
            if not auth_response or auth_response['id'] == -1:
                self.logger.error("Ошибка аутентификации RCON: неверный пароль")
                return None
            
            # Отправляем команду
            command_packet = self._create_rcon_packet(2, command)
            sock.send(command_packet)
            
            # Получаем ответ
            response = self._receive_rcon_packet(sock)
            
            # Закрываем соединение
            sock.close()
            
            if response:
                return response['data'].strip()
            else:
                return None
                
        except socket.timeout:
            self.logger.error(f"Таймаут при подключении к RCON: {self.rcon_host}:{self.rcon_port}")
            return None
        except ConnectionRefusedError:
            self.logger.error(f"Не удалось подключиться к RCON: {self.rcon_host}:{self.rcon_port}")
            return None
        except Exception as e:
            self.logger.error(f"Ошибка при отправке RCON команды: {e}")
            return None
    
    def _create_rcon_packet(self, packet_type: int, data: str) -> bytes:
        """Создает пакет RCON"""
        # ID пакета (обычно 1)
        packet_id = 1
        
        # Преобразуем данные в bytes
        data_bytes = data.encode('utf-8') + b'\x00'
        
        # Длина пакета (без учета 4 байтов длины)
        packet_length = 4 + 4 + len(data_bytes) + 1
        
        # Создаем пакет
        packet = bytearray()
        packet.extend(packet_length.to_bytes(4, 'little'))  # Длина
        packet.extend(packet_id.to_bytes(4, 'little'))      # ID
        packet.extend(packet_type.to_bytes(4, 'little'))    # Тип
        packet.extend(data_bytes)                           # Данные
        packet.extend(b'\x00')                              # Конец строки
        
        return bytes(packet)
    
    def _receive_rcon_packet(self, sock: socket.socket) -> Optional[dict]:
        """Получает и парсит пакет RCON"""
        try:
            # Получаем длину пакета
            length_data = sock.recv(4)
            if len(length_data) < 4:
                return None
            
            packet_length = int.from_bytes(length_data, 'little')
            
            # Получаем остальные данные пакета
            packet_data = sock.recv(packet_length)
            if len(packet_data) < packet_length:
                return None
            
            # Парсим пакет
            packet_id = int.from_bytes(packet_data[0:4], 'little')
            packet_type = int.from_bytes(packet_data[4:8], 'little')
            data = packet_data[8:-1].decode('utf-8', errors='ignore')  # Пропускаем последний нулевой байт
            
            return {
                'id': packet_id,
                'type': packet_type,
                'data': data
            }
            
        except Exception as e:
            self.logger.error(f"Ошибка при получении RCON пакета: {e}")
            return None
    
    def _add_to_whitelist(self, nickname: str) -> Tuple[bool, str]:
        """Добавляет игрока в вайтлист"""
        if not self.rcon_enabled:
            return False, "RCON отключен"
        
        try:
            command = f"whitelist add {nickname}"
            response = self.send_rcon_command(command)
            
            if response and ("added to the whitelist" in response or "Added" in response):
                return True, f"Игрок {nickname} добавлен в вайтлист"
            elif response and "That player does not exist" in response:
                return False, f"Игрок {nickname} не существует"
            elif response and "already whitelisted" in response:
                return True, f"Игрок {nickname} уже в вайтлисте"
            else:
                return False, f"Неизвестная ошибка: {response}"
                
        except Exception as e:
            self.logger.error(f"Ошибка при добавлении в вайтлист: {e}")
            return False, f"Ошибка RCON: {str(e)}"
    
    def _remove_from_whitelist(self, nickname: str) -> Tuple[bool, str]:
        """Удаляет игрока из вайтлиста"""
        if not self.rcon_enabled:
            return False, "RCON отключен"
        
        try:
            command = f"whitelist remove {nickname}"
            response = self.send_rcon_command(command)
            
            if response and ("removed from the whitelist" in response or "Removed" in response):
                return True, f"Игрок {nickname} удален из вайтлиста"
            else:
                return False, f"Не удалось удалить: {response}"
                
        except Exception as e:
            self.logger.error(f"Ошибка при удалении из вайтлиста: {e}")
            return False, f"Ошибка RCON: {str(e)}"
    
    def _check_whitelist(self, nickname: str) -> Tuple[bool, str]:
        """Проверяет, есть ли игрок в вайтлисте"""
        if not self.rcon_enabled:
            return False, "RCON отключен"
        
        try:
            command = f"whitelist list"
            response = self.send_rcon_command(command)
            
            if response and nickname in response:
                return True, f"Игрок {nickname} уже в вайтлисте"
            else:
                return False, f"Игрок {nickname} не найден в вайтлисте"
                
        except Exception as e:
            self.logger.error(f"Ошибка при проверке вайтлиста: {e}")
            return False, f"Ошибка RCON: {str(e)}"
    
    def _get_whitelist(self) -> Tuple[bool, str]:
        """Получает весь список вайтлиста"""
        if not self.rcon_enabled:
            return False, "RCON отключен"
        
        try:
            command = f"whitelist list"
            response = self.send_rcon_command(command)
            
            if response:
                # Очищаем ответ от лишней информации
                if "There are" in response and ":" in response:
                    players = response.split(":", 1)[1].strip()
                    return True, players
                else:
                    return True, response.strip()
            else:
                return False, "Не удалось получить вайтлист"
                
        except Exception as e:
            self.logger.error(f"Ошибка при получении вайтлиста: {e}")
            return False, f"Ошибка RCON: {str(e)}"

def init_checker(rcon_host: str, rcon_port: int, rcon_password: str) -> SimpleChecker:
    """Инициализирует проверщик"""
    try:
        if not rcon_host or not rcon_port or not rcon_password:
            logger.warning("RCON не настроен, проверщик будет работать в ограниченном режиме")
            return SimpleChecker("", 0, "")
        
        checker = SimpleChecker(rcon_host, rcon_port, rcon_password)
        
        # Проверяем подключение
        if checker.rcon_enabled:
            test_response = checker.send_rcon_command("list")
            if test_response:
                logger.info(f"RCON подключен успешно: {rcon_host}:{rcon_port}")
            else:
                logger.warning(f"RCON подключен, но команды не работают")
        
        return checker
        
    except Exception as e:
        logger.error(f"Ошибка при инициализации проверщика: {e}")
        return SimpleChecker("", 0, "")