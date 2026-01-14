from struct import *
import socket
from _thread import *


# Server header
#  0               16                31
#  +--------+-------+--------+--------+
#  |  type  |rescode|   op   |   N1   |
#  +----------------+--------+--------+
#  |           Message.....           |
#  +----------------+--------+--------+


# Error Response Codes
# 0 -> no error
# 1 -> more array elements than allowed
# 2 -> array elements outside of allowed bounds
# 3 -> in subtraction operation, arrays do not have the same size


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


def unpack_array(format, buffer, array_size, element_size):
    """
    Input:
        format: the format by which to unpack the array
        buffer: the buffer from which to unpack
        array_size: the number of elements of the array
        element_size: the number of bytes each element takes
    Output:
        The unpacked array.
    """
    return [unpack_from(format, buffer, i * element_size)[0] for i in range(array_size)]


def pack_response(msg_type, msg_response_code, msg_operation, msg_N1, result):
    packed_message = pack("!BBBB", msg_type, msg_response_code, msg_operation, msg_N1)
    if msg_operation == 1:  # multiplication
        packed_message += pack("!i", result)
    elif msg_operation == 2:  # average
        packed_message += pack("!f", result)
    elif msg_operation == 3:  # subtraction
        for number in result:
            packed_message += pack("!i", number)
    return packed_message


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


def multiply_array_elements(array):
    result = 1
    for array_element in array:
        result *= array_element
    return result


def average_array_elements(array):
    return sum(array) / len(array)


def subtract_arrays_elements(array1, array2):
    return [array1[i] - array2[i] for i in range(len(array1))]


############################################################################################################################


def receive_request(conn):
    """
    Input:
        The connection socket
    Output:
        msg_type: the type of message sent by te client
        msg_operation: the type of operation requested by the client
        msg_N1: the length of the 1st array to be used for operations
        msg_N2: the length of the 2nd array to be used for operations
        array1: the 1st array to be used for operations
        array2: the 2nd array to be used for operations
    Logic:
        Uses the connection socket to receive the message.
        It unpacks the first bytes for 4 bytes of the message
        as specified in the client header.
        Based on the type of the operation specified by the client,
        it unpacks the array (arrays) accordingly.
        Handles cases where the message type is not a request
        and where no operation is specified.
    """
    array1 = []
    array2 = []
    # receive the first 4 bytes (they remain static regardless of the type of operation requested)
    message = conn.recv(4)
    msg_type, msg_operation, msg_N1, msg_N2 = unpack_from("!BBBB", message, 0)
    msg_padding_size = get_padding_size_client_header(msg_operation, msg_N1, msg_N2)

    # if not a request
    if msg_type != 0:
        return msg_type, msg_operation, msg_N1, msg_N2, array1, array2

    # if no operation requested
    if msg_operation == 0:
        return msg_type, msg_operation, msg_N1, msg_N2, array1, array2

    if msg_operation == 1:  # multiplication (signed chars - 1 byte each)
        rest_of_message = conn.recv(msg_N1 + msg_padding_size)
        array1 = unpack_array("!b", rest_of_message, msg_N1, 1)

    elif msg_operation == 2:  # average (unsigned chars - 1 byte each)
        # receive the rest of the message
        rest_of_message = conn.recv(msg_N1 + msg_padding_size)
        array1 = unpack_array("!B", rest_of_message, msg_N1, 1)

    elif msg_operation == 3:  # subtraction (unsigned short - 2 bytes each)
        rest_of_message = conn.recv(msg_N1 * 2)
        array1 = unpack_array("!H", rest_of_message, msg_N1, 2)
        rest_of_message = conn.recv(msg_N2 * 4 + msg_padding_size)
        array2 = unpack_array("!H", rest_of_message, msg_N2, 2)

    return msg_type, msg_operation, msg_N1, msg_N2, array1, array2


def respond_to_request(conn, msg_response_code, msg_operation, msg_N1, result):
    """
    Input:
        conn: the connection socket
        msg_response_code: the response code for the message as defined by the server header
        msg_operation: the operation performed by the server
        msg_N1: the size of the first array (or of both arrays since they have the same size)
        result: the result of the operation specified by the client
    Output:
        Error code returned by socket.sendall(...)
    Logic:
        Uses the connection socket to respond to the client.
        Sends back the result of the requested operation based on the data (array or arrays) the client included in the request.
    """
    # set message type to respond
    msg_type = 1
    packed_message = pack_response(
        msg_type, msg_response_code, msg_operation, msg_N1, result
    )
    err = conn.sendall(packed_message)
    # return errors if they exist
    return err


def check_errors(msg_operation, msg_N1, msg_N2, array1, array2):
    msg_response_code = 0
    if msg_operation == 1:
        msg_response_code = check_multiplication_errors(msg_N1, array1)
    elif msg_operation == 2:
        msg_response_code = check_average_errors(msg_N1, array1)
    elif msg_operation == 3:
        msg_response_code = check_subtraction_errors(msg_N1, msg_N2, array1, array2)
    # if errors where found return that no operation was performed
    if msg_response_code != 0:
        msg_operation = 0
    return msg_response_code, msg_operation


def get_result(msg_operation, array1, array2):
    if msg_operation == 1:
        return multiply_array_elements(array1)
    if msg_operation == 2:
        return average_array_elements(array1)
    if msg_operation == 3:
        return subtract_arrays_elements(array1, array2)
    # in case of error
    return None


def client_thread(conn, addr):
    while 1:
        # Print info: Connected address, Server IP & Port, Client IP & Port
        print("Connected by:", addr)
        print("Server Socket port: ", conn.getsockname())
        print("Client Socket port: ", conn.getpeername())

        # receive client request
        try:
            msg_type, msg_operation, msg_N1, msg_N2, array1, array2 = receive_request(
                conn
            )
        except:
            print(f"Nothing was received...\nThe client closed the connection")
            return

        # check for errors
        msg_response_code, msg_operation = check_errors(
            msg_operation, msg_N1, msg_N2, array1, array2
        )

        result = 0
        # if no errors where found calculate result
        if msg_response_code == 0:
            result = get_result(msg_operation, array1, array2)

        # if no result is calculated return 0 as the result
        # respond to client
        err = respond_to_request(conn, msg_response_code, msg_operation, msg_N1, result)

        # Print any errors if they exist
        print(err)


def main():
    # listen to all IPs on the interface
    server_IP = ""
    # Port to listen to
    server_port = 12345
    close = False

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.bind((server_IP, server_port))
        print(f"The server is ready to receive at port: {server_port}")
        server_socket.listen()

        thread_count = 0
        while not close:
            # conn = connection socket
            # addr = address
            conn, addr = server_socket.accept()

            start_new_thread(client_thread, (conn, addr))

            thread_count += 1
            print(f"thread count = {thread_count}")

            if thread_count == 5:
                server_socket.close()


# start server
main()
