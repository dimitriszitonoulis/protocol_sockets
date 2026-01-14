from struct import *
import socket


"""
General header
 0               16                31
 +--------+-------+--------+--------+
 |  type  |   op  |   N1   |   N2   |
 +----------------+--------+--------+
 |           Message.....  |Padding |
 +----------------+--------+--------+

Header explanation:

Types of operations (op):
No operation -> 0
Multiplication -> 1
Average -> 2
Subtraction -> 3
"""


############################################################################################################################
# Helper functions


def get_padding_size_client_header(msg_operation, array1_size, array2_size):
    """
    Input:
        msg_operation: the type of operation
        array1_size: the number of elements of the 1starray
        array2_size the number of elemements of the 2nd array
    Output:
        the size of the padding for the client header in bytes
    Logic:
        The header must be 32bit aligned (32 bits = 4 bytes).
        padding = (4 - (the size of the message in bytes) % 4 ) % 4
    """
    if msg_operation == 1:
        # each element is a signed char - byte
        msg_size_bytes = array1_size
    elif msg_operation == 2:
        # each element is an unsigned char - 1 byte
        msg_size_bytes = array1_size
    elif msg_operation == 3:
        # each element is an unsigned short
        msg_size_bytes = (array1_size + array2_size) * 2
    return (4 - msg_size_bytes % 4) % 4


def pack_message(
    msg_type, msg_operation, msg_N1, msg_N2, msg_array1, msg_array2, msg_pad_size
):
    # pack the static portion of the message first
    packed_message = pack("!BBBB", msg_type, msg_operation, msg_N1, msg_N2)
    if msg_operation == 1:  # multiplication
        # pack each number of the array as a signed char
        for number in msg_array1:
            packed_message += pack("!b", number)
    elif msg_operation == 2:  # average
        # pack each number of the array as an unsigned char
        for number in msg_array1:
            packed_message += pack("!B", number)
    elif msg_operation == 3:  # subtraction
        # pack each number of the two arrays as an unsinged short
        for number in msg_array1:
            packed_message += pack("!H", number)
        for number in msg_array2:
            packed_message += pack("!H", number)
    # add padding
    if msg_pad_size > 0:
        packed_message += pack(str(msg_pad_size) + "x")
    return packed_message


def print_error_message(msg_response_code):
    if msg_response_code == 1:
        print("The array contains more elements than allowed")
    if msg_response_code == 2:
        print("Array elements are outside of allowed bounds")
    if msg_response_code == 3:
        print("The arrays do not have the same size")


def check_errors(msg_operation, array1, array2, msg_N1, msg_N2):
    msg_response_code = 0
    if msg_operation == 1:
        msg_response_code = check_multiplication_errors(msg_N1, array1)
    elif msg_operation == 2:
        msg_response_code = check_average_errors(msg_N1, array1)
    elif msg_operation == 3:
        msg_response_code = check_subtraction_errors(msg_N1, msg_N2, array1, array2)
    else:
        print("A valid operation must be requested (a number between 1 and 3)")
    # if errors where found return that no operation was performed
    if msg_response_code != 0:
        msg_operation = 0
    return msg_response_code, msg_operation


def check_multiplication_errors(msg_N1, array1):
    if msg_N1 < 2 or msg_N1 > 10:
        return 1
    for element in array1:
        if element < -5 or element > 5:
            return 2
    return 0


def check_average_errors(msg_N1, array1):
    if msg_N1 < 2 or msg_N1 > 20:
        return 1
    for element in array1:
        if element < 0 or element > 20:
            return 2
    return 0


def check_subtraction_errors(msg_N1, msg_N2, array1, array2):
    if msg_N1 != msg_N2:
        return 3
    if (msg_N1 < 1 or msg_N1 > 10) or (msg_N2 < 2 or msg_N2 > 10):
        return 1
    for element in array1:
        if element < 0 or element > 60000:
            return 2
    for element in array2:
        if element < 0 or element > 60000:
            return 2
    return 0


# end of helper functions
############################################################################################################################


def make_request(client_socket, msg_operation, msg_array1, msg_array2=None):
    # in case of multiplication or average calculation set msg_array2 as empty array
    if msg_array2 is None:
        msg_array2 = []

    # msg_type = REQUEST
    msg_type = 0
    msg_N1 = len(msg_array1)
    msg_N2 = len(msg_array2)

    msg_response_code, msg_operation = check_errors(
        msg_operation, msg_array1, msg_array2, msg_N1, msg_N2
    )

    # if errors where found
    if msg_response_code != 0:
        print_error_message(msg_response_code)
        return msg_response_code
    print("No errors where found\nSending message...")

    # send the request
    send_request(
        client_socket, msg_type, msg_operation, msg_N1, msg_N2, msg_array1, msg_array2
    )

    return 0


def send_request(
    client_socket, msg_type, msg_operation, msg_N1, msg_N2, msg_array1, msg_array2
):
    msg_pad_size = get_padding_size_client_header(msg_operation, msg_N1, msg_N2)

    packed_message = pack_message(
        msg_type, msg_operation, msg_N1, msg_N2, msg_array1, msg_array2, msg_pad_size
    )
    client_socket.sendall(packed_message)
    return 0


def receive_response(client_socket):
    # Receive the first 4 bytes (they are static according to the server's header)
    response = client_socket.recv(4)
    msg_type, msg_response_code, msg_operation, msg_N1 = unpack_from(
        "!BBBB", response, 0
    )
    # in case of error
    if msg_response_code != 0:
        return msg_type, msg_response_code, msg_operation, msg_N1, None

    # if no error unpack the result based on the type of operation initially requested
    if msg_operation == 1:  # multiplication (int)
        rest_of_message = client_socket.recv(4)
        result = unpack_from("!i", rest_of_message, 0)[0]
    elif msg_operation == 2:  # average (float)
        rest_of_message = client_socket.recv(4)
        result = unpack_from("!f", rest_of_message, 0)[0]
    elif msg_operation == 3:  # subtraction (int)
        result = []
        # Must get the result array which is an array of integers with size msg_N1,
        # so receive the next (msg_N1*4) bytes
        rest_of_message = client_socket.recv(msg_N1 * 4)
        for current_byte in range(0, msg_N1):
            number = unpack_from("!i", rest_of_message, current_byte * 4)
            result.append(number[0])

    return msg_type, msg_response_code, msg_operation, msg_N1, result


def main():
    server_IP = "127.0.0.1"
    server_port = 12345

    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client_socket.connect((server_IP, server_port))

    times_request_made = 4

    for i in range(times_request_made):
        print("----------------------------------------------------------------------")
        print(f"Client number = {i}")

        # Uncomment for multiplication
        msg_operation = 1

        # Uncomment for average
        # msg_operation = 2

        # Uncomment for subtraction
        # msg_operation = 3

        # The arrays used for the operations
        array1 = [2, 2, 2, 2]
        array2 = [1, 1, 1, 1]  # only used if subtraction is chosen

        # make the request
        # if everything is alright the request is sent to the server
        # otherwise nothing happens and an error message is shown
        msg_response_code = make_request(client_socket, msg_operation, array1, array2)

        # if an error was detected
        if msg_response_code != 0:
            continue

        # initialize variables
        msg_type, msg_response_code, msg_operation, msg_N1, result = (0, 0, 0, 0, 0)

        try:
            msg_type, msg_response_code, msg_operation, msg_N1, result = (
                receive_response(client_socket)
            )
        except:
            print("Could not receive server response\nFatal error")
            continue

        print("Received response")
        if msg_response_code != 0:
            print_error_message(msg_response_code)
        else:
            print("No errors where found")
            print(f"msg_type = {msg_type}")
            print(f"msg_response_code = {msg_response_code}")
            print(f"msg_operation = {msg_operation}")
            print(f"msg_N1 = {msg_N1}")
            print(f"result = {result}")

    print("Closing socket")
    client_socket.close()


# Start client
main()
